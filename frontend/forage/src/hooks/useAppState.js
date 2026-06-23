import { useEffect, useMemo, useState } from "react";
import { DEFAULT_INPUT_SCOPE, INPUT_SCOPES, OBJECTIVES } from "../constants";
import { getCorporaAPI } from "../utils/api";

const useAppState = (user) => {
  const [corpora, setCorpora] = useState({});
  const [isLoadingCorpora, setIsLoadingCorpora] = useState(true);

  // Form state
  const [form, setForm] = useState({
    selectedCorpora: [],
    analysisInput: "Relevant speaker turns (top 100)",
    analysisModel: "GPT 5.2",
    objective: "generate_themes",
    subject: "",
    customObjective: "",
    dateRange: null,
    useDateRange: false,
    restrictToHighlights: false,
  });

  // Results state
  const [results, setResults] = useState({
    searchResults: [],
    analysis: "",
    isLoading: false,
    isAnalysisLoading: false,
    rerankedResults: [],
  });

  // UI state
  const [ui, setUi] = useState({
    showHelp: false,
    currentPage: "search", // 'search' | 'admin'
  });

  // Load corpora on mount and when auth state changes
  useEffect(() => {
    const loadCorpora = async () => {
      setIsLoadingCorpora(true);
      try {
        const response = await getCorporaAPI();
        setCorpora(response.corpora ?? {});
      } catch (error) {
        console.error("Failed to load corpora:", error);
      } finally {
        setIsLoadingCorpora(false);
      }
    };

    loadCorpora();
  }, [user]);

  // Computed values
  const computed = useMemo(() => {
    const inputScope =
      INPUT_SCOPES.find((scope) => scope[0] === form.analysisInput)?.[1] ||
      DEFAULT_INPUT_SCOPE;
    const model = "gpt-5.2";
    const userInput =
      form.objective === "other"
        ? form.customObjective
        : OBJECTIVES[form.objective]?.prompt_template?.replace(
            "%s",
            form.subject,
          ) || "";

    return { inputScope, model, userInput };
  }, [form.analysisInput, form.objective, form.customObjective, form.subject]);

  // State setters
  const updateForm = (updates) => setForm((prev) => ({ ...prev, ...updates }));
  const updateResults = (updates) =>
    setResults((prev) => ({ ...prev, ...updates }));
  const updateUI = (updates) => setUi((prev) => ({ ...prev, ...updates }));

  return {
    corpora,

    isLoadingCorpora,
    form,
    results,
    ui,
    computed,
    updateForm,
    updateResults,
    updateUI,
  };
};

export { useAppState };
