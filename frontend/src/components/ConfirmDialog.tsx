import { useRef } from "react";
import {
  AlertDialog,
  AlertDialogBody,
  AlertDialogContent,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogOverlay,
  Button,
} from "@chakra-ui/react";

type ConfirmDialogProps = {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: string;
  description: string;
  confirmLabel?: string;
};

/** Reusable destructive-action confirmation using the app's surface styling. */
export function ConfirmDialog({
  isOpen,
  onClose,
  onConfirm,
  title,
  description,
  confirmLabel = "Delete",
}: ConfirmDialogProps) {
  const cancelRef = useRef<HTMLButtonElement>(null);

  return (
    <AlertDialog isOpen={isOpen} leastDestructiveRef={cancelRef} onClose={onClose} isCentered>
      <AlertDialogOverlay bg="rgba(10,12,17,0.55)" backdropFilter="blur(4px)">
        <AlertDialogContent
          bg="surface"
          borderWidth="1px"
          borderColor="app.border"
          borderRadius="2xl"
          boxShadow="lifted"
        >
          <AlertDialogHeader fontWeight={750} letterSpacing="-0.02em" fontSize="lg">
            {title}
          </AlertDialogHeader>
          <AlertDialogBody color="app.muted" fontSize="sm" pb={6}>
            {description}
          </AlertDialogBody>
          <AlertDialogFooter>
            <Button ref={cancelRef} variant="ghost" onClick={onClose}>
              Cancel
            </Button>
            <Button ml={3} colorScheme="red" onClick={onConfirm}>
              {confirmLabel}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialogOverlay>
    </AlertDialog>
  );
}
