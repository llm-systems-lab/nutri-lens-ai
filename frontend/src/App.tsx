import { useEffect } from "react";
import { Box } from "@chakra-ui/react";

import { AppHeader } from "./components/AppHeader";
import { HistoryPage } from "./pages/HistoryPage";
import { ResultsPage } from "./pages/ResultsPage";
import { UploadPage } from "./pages/UploadPage";
import { ROUTES, useRoute } from "./hooks/useRoute";
import { cleanupHistory } from "./lib/history";

const KNOWN_ROUTES: string[] = [ROUTES.upload, ROUTES.results, ROUTES.history];

export default function App() {
  const { path, search, navigate } = useRoute();

  useEffect(() => {
    // Enforce the history retention limits on app initialization.
    void cleanupHistory();
  }, []);

  useEffect(() => {
    if (!KNOWN_ROUTES.includes(path)) {
      navigate(ROUTES.upload, { replace: true });
    }
  }, [path, navigate]);

  return (
    <Box minH="100vh" bg="app.bg">
      <AppHeader navigate={navigate} />
      {path === ROUTES.results ? (
        <ResultsPage navigate={navigate} search={search} />
      ) : path === ROUTES.history ? (
        <HistoryPage navigate={navigate} />
      ) : (
        <UploadPage navigate={navigate} />
      )}
    </Box>
  );
}
