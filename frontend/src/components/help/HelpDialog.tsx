import {
  Modal,
  ModalBody,
  ModalCloseButton,
  ModalContent,
  ModalHeader,
  ModalOverlay,
  Text,
} from "@chakra-ui/react";

import { HowItWorks } from "./HowItWorks";

type HelpDialogProps = {
  isOpen: boolean;
  onClose: () => void;
};

/** Centered dialog with the "How it works" steps. */
export function HelpDialog({ isOpen, onClose }: HelpDialogProps) {
  return (
    <Modal isOpen={isOpen} onClose={onClose} size="lg" isCentered>
      <ModalOverlay bg="rgba(10,12,17,0.55)" backdropFilter="blur(4px)" />
      <ModalContent
        bg="surface"
        borderWidth="1px"
        borderColor="app.border"
        borderRadius="2xl"
        boxShadow="lifted"
      >
        <ModalHeader borderBottomWidth="1px" borderColor="app.border" letterSpacing="-0.01em">
          How it works
          <Text fontSize="sm" fontWeight={500} color="app.muted" mt={1}>
            Three steps from photo to a scannable macro breakdown.
          </Text>
        </ModalHeader>
        <ModalCloseButton top={4} />
        <ModalBody py={6} px={{ base: 5, md: 6 }}>
          <HowItWorks />
        </ModalBody>
      </ModalContent>
    </Modal>
  );
}
