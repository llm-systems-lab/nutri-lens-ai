import type { MouseEvent } from "react";
import {
  Box,
  Container,
  Flex,
  HStack,
  IconButton,
  Link,
  Text,
  useColorMode,
  useDisclosure,
} from "@chakra-ui/react";

import { ROUTES, type Navigate } from "../hooks/useRoute";
import { HelpDrawer } from "./help/HelpDrawer";
import { LogoMark, MoonIcon, QuestionIcon, SunIcon } from "./icons";

export function AppHeader({ navigate }: { navigate: Navigate }) {
  const { colorMode, toggleColorMode } = useColorMode();
  const { isOpen, onOpen, onClose } = useDisclosure();

  const goHome = (event: MouseEvent<HTMLAnchorElement>) => {
    if (event.defaultPrevented) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    navigate(ROUTES.upload);
  };

  return (
    <>
      <Box
        position="sticky"
        top={0}
        zIndex={20}
        borderBottomWidth="1px"
        borderColor="app.border"
        backdropFilter="saturate(180%) blur(14px)"
        _light={{ bg: "rgba(248,249,245,0.82)" }}
        _dark={{ bg: "rgba(16,19,18,0.74)" }}
      >
        <Container maxW="6xl" px={{ base: 4, md: 6 }}>
          <Flex h="64px" align="center" justify="space-between">
            <Link
              href={ROUTES.upload}
              onClick={goHome}
              display="inline-flex"
              alignItems="center"
              borderRadius="xl"
              aria-label="NutriLens AI home"
              _hover={{ textDecoration: "none", opacity: 0.85 }}
            >
              <HStack spacing={2.5}>
                <LogoMark boxSize={7} />
                <HStack spacing={1.5} align="baseline">
                  <Text fontWeight={800} fontSize="lg" letterSpacing="-0.03em">
                    NutriLens
                  </Text>
                  <Text fontSize="xs" fontWeight={700} color="brand.softText" letterSpacing="0.14em">
                    AI
                  </Text>
                </HStack>
              </HStack>
            </Link>

            <HStack spacing={2}>
              <Text display={{ base: "none", sm: "block" }} fontSize="xs" color="app.muted" fontWeight={600}>
                Nutrition by USDA FoodData Central
              </Text>
              <IconButton
                aria-label="How it works"
                icon={<QuestionIcon boxSize={5} />}
                variant="ghost"
                borderRadius="full"
                onClick={onOpen}
              />
              <IconButton
                aria-label="Toggle color theme"
                icon={colorMode === "dark" ? <SunIcon boxSize={5} /> : <MoonIcon boxSize={5} />}
                variant="ghost"
                borderRadius="full"
                onClick={toggleColorMode}
              />
            </HStack>
          </Flex>
        </Container>
      </Box>
      <HelpDrawer isOpen={isOpen} onClose={onClose} />
    </>
  );
}
