import { useEffect } from "react";
import { Box } from "@chakra-ui/react";

import { AppHeader } from "./components/AppHeader";
import { ResultsPage } from "./pages/ResultsPage";
import { UploadPage } from "./pages/UploadPage";
import { ROUTES, useRoute } from "./hooks/useRoute";

export default function App() {
  const { path, navigate } = useRoute();

  useEffect(() => {
    if (path !== ROUTES.upload && path !== ROUTES.results) {
      navigate(ROUTES.upload, { replace: true });
    }
  }, [path, navigate]);

  return (
    <Box minH="100vh" bg="app.bg">
      <AppHeader navigate={navigate} />
      {path === ROUTES.results ? (
        <ResultsPage navigate={navigate} />
      ) : (
        <UploadPage navigate={navigate} />
      )}
    </Box>
  );
}
