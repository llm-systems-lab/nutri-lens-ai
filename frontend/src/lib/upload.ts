import { z } from "zod";

import { ALLOWED_TYPES, MAX_FILE_SIZE } from "../api";

export const ACCEPT = ALLOWED_TYPES.join(",");

export const uploadSchema = z.object({
  file: z
    .instanceof(File)
    .optional()
    .refine((file) => file != null, "Choose a food photo to analyze.")
    .refine(
      (file) => file == null || ALLOWED_TYPES.includes(file.type),
      "Use a JPEG, PNG, or WebP image.",
    )
    .refine(
      (file) => file == null || file.size <= MAX_FILE_SIZE,
      "Images must be 10 MB or smaller.",
    ),
});

export type UploadFormValues = z.infer<typeof uploadSchema>;
