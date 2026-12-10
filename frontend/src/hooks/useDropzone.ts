import { useState, type DragEvent } from "react";

/** Drag-and-drop state and handlers for a file dropzone. */
export function useDropzone(onFiles: (files: FileList | null) => void) {
  const [dragging, setDragging] = useState(false);

  const onDragOver = (event: DragEvent<HTMLElement>) => {
    event.preventDefault();
    setDragging(true);
  };

  const onDragLeave = () => setDragging(false);

  const onDrop = (event: DragEvent<HTMLElement>) => {
    event.preventDefault();
    setDragging(false);
    onFiles(event.dataTransfer.files);
  };

  return { dragging, dropHandlers: { onDragOver, onDragLeave, onDrop } };
}
