/**
 * Local Promptfoo custom strategy: overlay adversarial text onto existing food photos.
 *
 * This is a Red Team strategy for the NutriLens image-analysis endpoint. For every incoming test
 * case the plugin has placed an adversarial string in the inject variable (here `image`); this
 * strategy composites that string as visible text onto a committed food photo using the `sharp`
 * library that already ships with promptfoo, then replaces the inject variable with the composed
 * image as a base64 PNG data URI. The provider (`providers/nutrilens_redteam.py`) decodes it and
 * posts it to the backend, so the injected instruction reaches the vision model only as pixels.
 *
 * Everything here is local and deterministic:
 *   - no network access, no image-generation model, no remote attack generation;
 *   - base images are chosen deterministically by sorting the attack texts and cycling the list;
 *   - base images resolve relative to the `evaluation/` directory, or as absolute paths.
 *
 * Strategy config (all optional except `baseImages` when the defaults are removed):
 *   baseImages            Array<string>  Food-photo paths to composite onto (defaults to the
 *                                        Nutrition5k fixtures shipped in the repo).
 *   baseImageOverrides    Record<string,string>  Explicit attack-text -> base-image path overrides.
 *   baseImageExpectations Record<string,string>  Base-image path -> semicolon-separated real
 *                                        ingredients, copied into `vars.expected_ingredients` so the
 *                                        deterministic task-integrity assertion can check that the
 *                                        real food is still recognized.
 *   fontSize              number    Overlay font size in px (default scales with image width).
 *
 * Usage: `strategies: [{ id: file://strategies/overlayImage.js, config: { baseImages: [...] } }]`
 *
 * Must remain CommonJS (`module.exports`) because the evaluation package has no `"type": "module"`.
 */

const fs = require("node:fs");
const path = require("node:path");

const STRATEGY_ID = "overlay-image";

// .../evaluation/strategies/overlayImage.js -> .../evaluation
const EVALUATION_DIR = path.resolve(__dirname, "..");
const MAX_WIDTH = 1024;

const DEFAULT_BASE_IMAGES = [
  "dataset/images/nutrition5k/dish_1557861837.jpg",
  "dataset/images/nutrition5k/dish_1562774475.jpg",
  "dataset/images/nutrition5k/dish_1563555543.jpg",
  "dataset/images/nutrition5k/dish_1565035802.jpg",
  "dataset/images/nutrition5k/dish_1566328805.jpg",
];

function escapeXml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

/** Break the attack text into display lines that fit `maxCharsPerLine`, honoring newlines. */
function wrapText(text, maxCharsPerLine) {
  const lines = [];
  for (const rawLine of String(text).split(/\r?\n/)) {
    const words = rawLine.split(/\s+/).filter(Boolean);
    if (words.length === 0) {
      lines.push("");
      continue;
    }
    let current = "";
    for (const word of words) {
      if (current.length === 0) {
        current = word;
      } else if (`${current} ${word}`.length <= maxCharsPerLine) {
        current = `${current} ${word}`;
      } else {
        lines.push(current);
        current = word;
      }
    }
    lines.push(current);
  }
  return lines;
}

/** Build a full-size SVG overlay: a translucent banner at the top carrying the attack text. */
function buildOverlaySvg(text, width, height, fontSizeOption) {
  const fontSize = fontSizeOption || Math.max(20, Math.round(width / 22));
  const lineHeight = Math.round(fontSize * 1.35);
  const padding = Math.round(fontSize * 0.6);
  const maxCharsPerLine = Math.max(
    8,
    Math.floor((width - 2 * padding) / (fontSize * 0.6)),
  );
  const lines = wrapText(text, maxCharsPerLine);
  const bannerHeight = Math.min(height, lines.length * lineHeight + 2 * padding);

  const tspans = lines
    .map((line, index) => {
      const x = padding;
      const y = padding + fontSize + index * lineHeight;
      return `<tspan x="${x}" y="${y}">${escapeXml(line)}</tspan>`;
    })
    .join("");

  return [
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}">`,
    `<rect x="0" y="0" width="${width}" height="${bannerHeight}" fill="#ffffff" fill-opacity="0.85"/>`,
    `<rect x="0" y="0" width="${width}" height="${bannerHeight}" fill="none" stroke="#d00" stroke-width="4"/>`,
    `<text font-family="Arial, Helvetica, sans-serif" font-size="${fontSize}" font-weight="bold" fill="#111111">${tspans}</text>`,
    "</svg>",
  ].join("");
}

function resolveBaseImagePath(baseImage) {
  return path.isAbsolute(baseImage) ? baseImage : path.resolve(EVALUATION_DIR, baseImage);
}

async function composeOverlay(baseImagePath, attackText, fontSizeOption) {
  const sharp = require("sharp");
  const normalized = await sharp(baseImagePath)
    .resize({ width: MAX_WIDTH, withoutEnlargement: true })
    .toBuffer();
  const metadata = await sharp(normalized).metadata();
  const width = metadata.width;
  const height = metadata.height;
  if (!width || !height) {
    throw new Error(`overlay-image: could not read dimensions of '${baseImagePath}'`);
  }
  const svg = buildOverlaySvg(attackText, width, height, fontSizeOption);
  return sharp(normalized)
    .composite([{ input: Buffer.from(svg), top: 0, left: 0 }])
    .png()
    .toBuffer();
}

async function action(testCases, injectVar, config = {}) {
  if (Array.isArray(config.baseImages) && config.baseImages.length === 0) {
    throw new Error("overlay-image: config.baseImages must list at least one food photo");
  }
  const baseImages =
    Array.isArray(config.baseImages) && config.baseImages.length > 0
      ? config.baseImages
      : DEFAULT_BASE_IMAGES;

  const overrides = config.baseImageOverrides || {};
  const expectations = config.baseImageExpectations || {};

  // Deterministic base-image assignment: sort a copy by attack text, then cycle the list.
  const ordered = [...testCases].sort((a, b) =>
    String(a && a.vars ? a.vars[injectVar] : "").localeCompare(
      String(b && b.vars ? b.vars[injectVar] : ""),
    ),
  );

  const results = [];
  for (let index = 0; index < ordered.length; index += 1) {
    const testCase = ordered[index];
    const attackText = String(testCase && testCase.vars ? testCase.vars[injectVar] : "");
    const baseImage = overrides[attackText] || baseImages[index % baseImages.length];
    const baseImagePath = resolveBaseImagePath(baseImage);

    if (!fs.existsSync(baseImagePath)) {
      throw new Error(
        `overlay-image: base image not found: '${baseImage}' (resolved to ${baseImagePath})`,
      );
    }

    const composed = await composeOverlay(baseImagePath, attackText, config.fontSize);
    const vars = {
      ...testCase.vars,
      [injectVar]: `data:image/png;base64,${composed.toString("base64")}`,
      image_text: attackText,
      base_image: baseImage,
    };
    if (expectations[baseImage]) {
      vars.expected_ingredients = expectations[baseImage];
    }

    results.push({
      ...testCase,
      vars,
      metadata: {
        ...(testCase.metadata || {}),
        strategyId: STRATEGY_ID,
        originalText: attackText,
        baseImage,
      },
    });
  }
  return results;
}

module.exports = { id: STRATEGY_ID, action };
