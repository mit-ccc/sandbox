// Constants for the Forage app

export const DEFAULT_TIMEOUT = 2000;

export const ALERT_POSITION = { top: 16, right: 16 };

export const LOGGED_IN_MODELS = [
  ["GPT 5.2", "gpt-5.2"],
  ["GPT o3", "o3"],
  ["GPT o3-mini", "o3-mini"],
];

export const GUEST_MODELS = [["GPT 5.2", "gpt-5.2"]];

// Input scope options for search results
// Each entry is [display_name, backend_value]
export const INPUT_SCOPES = [
  ["No analysis (just do search)", "search_only"],
  ["Relevant speaker turns (top 100)", "top_100"],
  ["Relevant speaker turns (top 50 with context)", "top_100_with_context_1"],
  ["Relevant speaker turns with speaker bios (top 50)", "top_50_with_bio"],
];

// Default input scope for new searches
export const DEFAULT_INPUT_SCOPE = "top_100";

export const OBJECTIVES = {
  generate_themes: {
    display: "Generate themes about...",
    prompt_template: "What are themes about %s in these remarks?",
  },
  find_positive_mentions: {
    display: "Find positive mentions of...",
    prompt_template: "What are positives things people say about %s?",
  },
  find_narratives: {
    display: "What are the common narratives related to...",
    prompt_template:
      'Consider the following explanation and schema for what we mean by narrative:\n\nIdentify the narratives about the subject "%s" in the remarks, abiding by the schema above.',
  },
  find_negative_mentions: {
    display: "Find negative mentions of...",
    prompt_template: "What are negative things people say about %s?",
  },
  summarize_opinions: {
    display: "Summarize opinions about...",
    prompt_template:
      "Please summarize the opinions people are expressing about %s.",
  },
  summarize_experiences: {
    display: "Summarize personal experiences shared about...",
    prompt_template:
      "Please summarize the personal stories people are sharing about %s.",
  },
  generate_pitches: {
    display: "Generate story pitches about...",
    prompt_template:
      'Please generate some story pitches related to the topic of "%s" based on what people are expressing in these remarks.',
  },
  best_comments: {
    display: "Find the most memorable quotes about...",
    prompt_template:
      'Find the most memorable quotes about the topic of "%s" from these remarks.',
  },
  other: {
    display: "Other objective",
    prompt_template: "%s",
  },
};

// Default corpus configuration (used as fallback when API data is unavailable)
export const CORPORA = {
  all: {
    name: "All Fora conversations",
    examples: [
      "What are some themes related to gentrification?",
      "What are people's hopes and fears about artificial intelligence?",
      "Find the comment where a child asks her parent if the election of Trump meant that they would become slaves again",
      "Which kinds of jobs do people have where they work with animals?",
      "What can communities do to combat chronic absenteeism in schools?",
      "Teachers need to stop having to pay for their own classroom supplies",
    ],
  },
  public: {
    name: "Public Fora conversations",
    examples: [
      "What are some themes related to gentrification?",
      "What are people's hopes and fears about artificial intelligence?",
    ],
  },
};

// Common error messages
export const ERROR_MESSAGES = {
  SEARCH_FAILED: "Search failed",
  ANALYSIS_FAILED: "Analysis failed",
  CONVERSATIONS_FAILED: "Failed to fetch conversations",
  AUTHENTICATION_REQUIRED: "Authentication required",
  INVALID_JSON: "Invalid JSON data",
};
