/** Cap the stored preview so a full-size photo cannot blow the sessionStorage quota. */
const MAX_PREVIEW_DIMENSION = 1280;
const PREVIEW_QUALITY = 0.82;

function readAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = () => reject(reader.error ?? new Error("Could not read the image."));
    reader.readAsDataURL(file);
  });
}

function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("Could not decode the image."));
    image.src = src;
  });
}

/** Downscale a decoded image to a JPEG data URL that is small enough to persist. */
async function downscale(src: string, maxDimension: number, quality: number): Promise<string> {
  const image = await loadImage(src);
  const scale = Math.min(1, maxDimension / Math.max(image.width, image.height));
  const width = Math.max(1, Math.round(image.width * scale));
  const height = Math.max(1, Math.round(image.height * scale));

  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  if (!context) throw new Error("Canvas is unavailable.");
  context.drawImage(image, 0, 0, width, height);
  return canvas.toDataURL("image/jpeg", quality);
}

/**
 * Read a selected `File` into a data URL for the `/results` preview.
 *
 * The image is downscaled when possible so the preview fits in sessionStorage; if any canvas
 * step fails (e.g. a malformed image) it falls back to the original data URL.
 */
export async function fileToPreviewDataUrl(file: File): Promise<string> {
  const raw = await readAsDataUrl(file);
  try {
    return await downscale(raw, MAX_PREVIEW_DIMENSION, PREVIEW_QUALITY);
  } catch {
    return raw;
  }
}
