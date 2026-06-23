import {
  Navigation,
  ToastProvider,
  useAuth,
  useToast,
} from "@ccc-sandbox/shared";
import { CssBaseline, Toolbar, Typography } from "@mui/material";
import { ThemeProvider } from "@mui/material/styles";
import React, { useEffect, useState } from "react";
import { BrowserRouter as Router } from "react-router-dom";
import "./App.css";
import { DatasetInfo } from "./components/DatasetInfo";
import { EmailCaptureModal } from "./components/EmailCaptureModal";
import { Footer } from "./components/Footer";
import { HelpSection } from "./components/HelpSection";
import { ResultsSection } from "./components/ResultsSection";
import { SearchForm } from "./components/SearchForm";
import { Settings } from "./components/Settings";
import {
  GUEST_MODELS,
  INPUT_SCOPES,
  LOGGED_IN_MODELS,
  OBJECTIVES,
} from "./constants";
import { useApi } from "./hooks/useApi";
import { useAppState } from "./hooks/useAppState";
import { theme } from "./theme";
import { analyzeAPI, searchAPI } from "./utils/api";

/**
 * Main Forage application component that handles search, analysis, and dataset management.
 * Integrates with the authentication system and provides a unified interface for
 * exploring conversation data through semantic search and AI-powered analysis.
 *
 * @param {Object} props - Component props
 * @param {Object} props.authProps - Authentication properties from sandbox
 * @param {boolean} props.authProps.isAuthenticated - Whether user is authenticated
 * @param {Object} props.authProps.user - User object with email and other details
 * @param {Function} props.authProps.logout - Logout function
 * @returns {JSX.Element} The Forage application interface
 */
function Forage({ authProps }) {
  const toast = useToast();
  const [showEmailCaptureModal, setShowEmailCaptureModal] = useState(false);
  const [committedSubject, setCommittedSubject] = useState("");
  const [committedCustomObjective, setCommittedCustomObjective] = useState("");

  // Determine authentication state based on sandbox auth
  const isAuthenticated = authProps?.isAuthenticated;
  const username = authProps?.user?.email || "";

  const {
    corpora,
    isLoadingCorpora,
    form,
    results,
    ui,
    computed,
    updateForm,
    updateResults,
    updateUI,
  } = useAppState(authProps?.user);

  // Show email capture modal if user has not seen it yet
  useEffect(() => {
    const hasSeenModal = localStorage.getItem("emailCaptureShown");

    if (!hasSeenModal) {
      setShowEmailCaptureModal(true);
      localStorage.setItem("emailCaptureShown", "true");
    }
  }, []);

  // Determine available models based on authentication
  const availableModels = isAuthenticated ? LOGGED_IN_MODELS : GUEST_MODELS;

  // Update computed model based on authentication
  const computedModel =
    availableModels.find((m) => m[0] === form.analysisModel)?.[1] ||
    availableModels[0]?.[1] ||
    "gpt-5.2";

  // API hook for search
  const { loading: isSearchLoading, execute: executeSearch } = useApi({
    onSuccess: (data) => {
      if (data?.searchErrors?.length) {
        toast.warning(
          "One or more collections couldn't be searched right now. Try again in an hour.",
        );
      }
      const resultCount = data?.results?.length || 0;
      if (resultCount === 0 && form.restrictToHighlights) {
        toast.success("No highlights found for this project");
      } else {
        toast.success(
          `Found ${resultCount} result${resultCount !== 1 ? "s" : ""}`,
        );
      }
    },
    onError: (error) => {
      toast.error(`Search failed: ${error.message}`);
    },
  });

  // API hook for analysis
  const { loading: isAnalysisLoading, execute: executeAnalysis } = useApi({
    onSuccess: () => {
      toast.success("Analysis completed!");
    },
    onError: (error) => {
      toast.error(`Analysis failed: ${error.message}`);
    },
  });

  /**
   * Handles the search operation, including executing the search and optionally running analysis.
   * Clears previous results, performs semantic search across selected corpora, and runs
   * AI-powered analysis if the input scope requires it.
   *
   * @async
   * @returns {Promise<void>}
   */
  const handleSearch = async () => {
    if (!form.subject.trim()) return;

    setCommittedSubject(form.subject);
    setCommittedCustomObjective(form.customObjective);

    // Clear previous results
    updateResults({
      searchResults: [],
      analysis: "",
      rerankedResults: [],
    });

    // Execute search
    const searchData = await executeSearch(async () => {
      const searchParams = {
        corpora: form.selectedCorpora,
        subject: form.subject,
        objective: form.objective,
        customObjective: form.customObjective,
        inputScope: computed.inputScope,
        user: username,
        dateRange: form.useDateRange ? form.dateRange : null,
        restrictToHighlights: form.restrictToHighlights,
      };
      return await searchAPI(searchParams);
    });

    if (searchData) {
      updateResults({ searchResults: searchData.results || [] });

      // Run analysis if needed
      if (computed.inputScope !== "search_only") {
        if (searchData.results && searchData.results.length > 0) {
          const analysisData = await executeAnalysis(async () => {
            const analysisParams = {
              userInput: computed.userInput,
              results: searchData.results,
              model: computedModel,
              inputScope: computed.inputScope,
              logId: searchData.logId,
              corpora: form.selectedCorpora,
            };
            return await analyzeAPI(analysisParams);
          });

          if (analysisData) {
            updateResults({
              analysis: analysisData.analysis,
              rerankedResults: analysisData.rerankedResults || [],
            });
          }
        } else {
          // No results to analyze
          updateResults({
            analysis: "No results found to analyze.",
            rerankedResults: [],
          });
        }
      }
    }
  };

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <div className="app">
        {/* Email Capture Modal */}
        <EmailCaptureModal
          isOpen={showEmailCaptureModal}
          onClose={() => setShowEmailCaptureModal(false)}
        />

        <div className="app-content">
          {/* Title */}
          <div className="title-section">
            <img
              src={`${import.meta.env.BASE_URL}assets/title.gif`}
              alt="Forage - Fora Retrieval-Augmented Generation search engine logo"
              className="title-image"
            />
            <Typography variant="h1">Forage</Typography>
            <Typography
              variant="h3"
              sx={{ fontWeight: 300, fontStyle: "italic", mt: 1.5, mb: 4 }}
            >
              Smart Search for Conversation Data
            </Typography>
          </div>

          {/* Help Section */}
          <HelpSection
            showHelp={ui.showHelp}
            setShowHelp={(value) => updateUI({ showHelp: value })}
          />

          {/* Dataset Information Section */}
          <DatasetInfo corpora={corpora} isLoading={isLoadingCorpora} />

          {/* Settings Section */}
          <Settings
            corpora={corpora}
            selectedCorpora={form.selectedCorpora}
            onCorporaChange={(value) => updateForm({ selectedCorpora: value })}
            analysisInput={form.analysisInput}
            onAnalysisInputChange={(value) =>
              updateForm({ analysisInput: value })
            }
            inputScopes={INPUT_SCOPES.map((scope) => ({
              label: scope[0],
              value: scope[1],
            }))}
            model={form.analysisModel}
            onModelChange={(value) => updateForm({ analysisModel: value })}
            availableModels={availableModels.map((model) => ({
              label: model[0],
              value: model[1],
            }))}
            username={username}
            dateRange={form.dateRange}
            onDateRangeChange={(value) => updateForm({ dateRange: value })}
            useDateRange={form.useDateRange}
            onUseDateRangeChange={(value) =>
              updateForm({ useDateRange: value })
            }
            restrictToHighlights={form.restrictToHighlights}
            onRestrictToHighlightsChange={(value) =>
              updateForm({ restrictToHighlights: value })
            }
          />

          {/* Search Form Section */}
          <SearchForm
            objective={form.objective}
            setObjective={(value) => updateForm({ objective: value })}
            subject={form.subject}
            setSubject={(value) => updateForm({ subject: value })}
            customObjective={form.customObjective}
            setCustomObjective={(value) =>
              updateForm({ customObjective: value })
            }
            isLoading={isSearchLoading}
            handleSearch={handleSearch}
            OBJECTIVES={OBJECTIVES}
          />
        </div>

        {/* Results Section */}
        <ResultsSection
          searchResults={results.searchResults}
          isSearchLoading={isSearchLoading}
          analysis={results.analysis}
          isAnalysisLoading={isAnalysisLoading}
          rerankedResults={results.rerankedResults}
          inputScope={computed.inputScope}
          subject={committedSubject}
          customObjective={committedCustomObjective}
        />

        <Footer />
      </div>
    </ThemeProvider>
  );
}

/**
 * Root Forage application wrapper that provides necessary context providers.
 * Sets up QueryClient for API state management, Toast notifications, and navigation.
 */
const ForageApp = () => {
  const { user, logout, loading } = useAuth();
  const isAuthenticated = !!user;
  const authProps = { user, logout, loading, isAuthenticated };

  return (
    <Router basename="/forage">
      <ToastProvider>
        <Navigation user={user} onLogout={logout} />
        <Toolbar />
        <Forage authProps={authProps} />
      </ToastProvider>
    </Router>
  );
};

export { ForageApp };
