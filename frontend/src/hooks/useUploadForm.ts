import { useEffect } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { uploadSchema, type UploadFormValues } from "../lib/upload";

type UseUploadFormParams = {
  onFileChange: (file: File | null) => void;
  onSubmit: (file: File) => void;
};

/**
 * React Hook Form + Zod state for the photo upload form.
 *
 * The selected `File` is stored via `setValue` (not a `register`ed file input), which avoids
 * React Hook Form reading the input's string value over the selection.
 */
export function useUploadForm({ onFileChange, onSubmit }: UseUploadFormParams) {
  const form = useForm<UploadFormValues>({
    resolver: zodResolver(uploadSchema),
    mode: "onChange",
    defaultValues: {},
  });

  const file = form.watch("file") ?? null;

  useEffect(() => {
    onFileChange(file);
  }, [file, onFileChange]);

  const submit = form.handleSubmit((values) => {
    if (values.file) onSubmit(values.file);
  });

  const selectFile = (next: File | null) => {
    if (next) {
      form.setValue("file", next, { shouldValidate: true, shouldDirty: true });
    } else {
      form.reset();
    }
  };

  const clear = () => {
    form.reset();
  };

  return {
    errors: form.formState.errors,
    file,
    submit,
    selectFile,
    clear,
  };
}
