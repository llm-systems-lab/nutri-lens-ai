import {
  Drawer,
  DrawerBody,
  DrawerCloseButton,
  DrawerContent,
  DrawerHeader,
  DrawerOverlay,
  Text,
} from "@chakra-ui/react";

import { HowItWorks } from "./HowItWorks";

type HelpDrawerProps = {
  isOpen: boolean;
  onClose: () => void;
};

/** Slide-in help panel (from the right) with the "How it works" steps. */
export function HelpDrawer({ isOpen, onClose }: HelpDrawerProps) {
  return (
    <Drawer isOpen={isOpen} onClose={onClose} placement="right" size="sm">
      <DrawerOverlay backdropFilter="blur(2px)" />
      <DrawerContent bg="surface">
        <DrawerCloseButton top={3} />
        <DrawerHeader borderBottomWidth="1px" borderColor="app.border" letterSpacing="-0.01em">
          How it works
          <Text fontSize="sm" fontWeight={500} color="app.muted" mt={1}>
            Three steps from photo to a scannable macro breakdown.
          </Text>
        </DrawerHeader>
        <DrawerBody py={6}>
          <HowItWorks />
        </DrawerBody>
      </DrawerContent>
    </Drawer>
  );
}
