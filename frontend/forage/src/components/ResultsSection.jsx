import DownloadIcon from "@mui/icons-material/Download";
import {
  Box,
  Button,
  CircularProgress,
  Container,
  Stack,
  Typography,
} from "@mui/material";
import React from "react";
import { DEFAULT_TIMEOUT } from "../constants";
import { downloadFile } from "../utils/download";

/**
 * Parses inline markdown formatting (bold, italic, links) into React elements.
 *
 * @param {string} text - Text with markdown formatting
 * @returns {Array<JSX.Element|string>} Array of React elements and strings
 */
const parseInlineFormatting = (text) => {
  // Strip <sup> and </sup> tags before processing
  text = text.replace(/<\/?sup>/g, "");

  // Split by markdown patterns while capturing them
  const parts = text.split(/(\*\*.*?\*\*|\*.*?\*|\[[^\]]+\]\(#cite-\d+\))/g);

  return parts
    .map((part, index) => {
      if (!part) return null;

      // Bold: **text**
      if (part.startsWith("**") && part.endsWith("**")) {
        return <strong key={index}>{part.slice(2, -2)}</strong>;
      }

      // Italic: *text* (but not bold)
      if (
        part.startsWith("*") &&
        part.endsWith("*") &&
        !part.startsWith("**")
      ) {
        return <em key={index}>{part.slice(1, -1)}</em>;
      }

      // Citation link: [text](#cite-N)
      const citationMatch = part.match(/\[([^\]]+)\]\(#cite-(\d+)\)/);
      if (citationMatch) {
        return (
          <CitationLink
            key={index}
            citationId={parseInt(citationMatch[2])}
            text={citationMatch[1]}
          />
        );
      }

      // Plain text
      return part;
    })
    .filter(Boolean); // Remove null entries
};

/**
 * Parses markdown text into React elements, handling line breaks and inline formatting.
 *
 * @param {string} text - Markdown text to parse
 * @returns {Array<JSX.Element>|null} Array of React elements or null if no text
 */
const parseMarkdown = (text) => {
  if (!text) return null;

  return text.split("\n").map((line, lineIndex) => (
    <React.Fragment key={lineIndex}>
      {line.trim() ? parseInlineFormatting(line) : null}
      <br />
    </React.Fragment>
  ));
};

/**
 * Citation link component that scrolls to and highlights the referenced result.
 *
 * @param {Object} props - Component props
 * @param {number} props.citationId - ID of the citation to link to
 * @param {string} props.text - Display text for the link
 * @returns {JSX.Element} The citation link element
 */
const CitationLink = ({ citationId, text }) => {
  /**
   * Handles clicking on a citation link to scroll to the referenced result.
   *
   * @param {Event} e - Click event
   * @returns {void}
   */
  const handleClick = (e) => {
    e.preventDefault();
    const el = document.querySelector(`[data-citation-id='${citationId}']`);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
      el.style.backgroundColor = "#fff3cd";
      setTimeout(() => {
        el.style.backgroundColor = "";
      }, DEFAULT_TIMEOUT);
    }
  };

  return (
    <a
      href={`#cite-${citationId}`}
      onClick={handleClick}
      style={{
        color: "#007bff",
        textDecoration: "none",
        cursor: "pointer",
        fontSize: "0.7em",
        verticalAlign: "super",
      }}
    >
      {text}
    </a>
  );
};

/**
 * Displays search results and AI-powered analysis side by side.
 * Handles both search-only mode and analysis mode with different layouts.
 *
 * @param {Object} props - Component props
 * @param {Array} props.searchResults - Array of search result objects
 * @param {string} props.analysis - AI-generated analysis text with citations
 * @param {boolean} props.isAnalysisLoading - Whether analysis is currently loading
 * @param {Array} props.rerankedResults - Results reordered by citation frequency
 * @param {string} props.inputScope - Current input scope setting
 * @param {string} props.subject - Search subject text
 * @param {string} props.customObjective - Custom objective text
 * @returns {JSX.Element|null} The results section or null if no results
 */
const ResultsSection = ({
  searchResults,
  analysis,
  isAnalysisLoading,
  rerankedResults,
  inputScope,
  subject,
  customObjective,
}) => {
  /**
   * Renders a single search result with speaker info and conversation details.
   *
   * @param {Object} result - Search result object
   * @param {number} index - Result index
   * @returns {JSX.Element} The rendered result
   */
  const renderResult = (result, index) => {
    const speakerName = result.speaker_name || "Unknown Speaker";
    const link = result.playback_link || "#";
    const conversationTitle =
      result.conversation_title || "Unknown Conversation";
    const startTime = result.start_time || "";

    return (
      <Box
        key={index}
        data-result-index={index}
        data-citation-id={result.res_idx || index}
        sx={{ mb: 2, pb: 2, borderBottom: "1px solid #eee" }}
      >
        <Box sx={{ display: "flex", alignItems: "flex-start", mb: 1 }}>
          <Typography
            variant="body1"
            sx={{
              fontWeight: "bold",
              color: "black",
              mr: 1,
              minWidth: "fit-content",
            }}
          >
            {result.res_idx || index + 1}. {speakerName}:
          </Typography>
        </Box>

        <Typography variant="body1" sx={{ mb: 1, lineHeight: 1.6, pl: 2 }}>
          {result.content}
        </Typography>

        <Box
          sx={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            pl: 2,
          }}
        >
          <Typography
            variant="body2"
            color="text.secondary"
            sx={{ fontStyle: "italic" }}
          >
            From{" "}
            <a
              href={link}
              target="_blank"
              rel="noopener noreferrer"
              style={{ color: "#007bff", textDecoration: "none" }}
            >
              {conversationTitle}
            </a>
            {startTime && `, ${startTime}`}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            <a
              href="#results"
              style={{ color: "#666", textDecoration: "none" }}
            >
              ↑
            </a>
          </Typography>
        </Box>
      </Box>
    );
  };

  if (searchResults.length === 0) {
    return null;
  }

  return (
    <Container maxWidth="xl" sx={{ mt: 6 }}>
      {inputScope === "search_only" ? (
        <Box>
          <Box
            sx={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              mb: 2,
            }}
          >
            <Typography variant="h2" component="h2" id="results">
              Search results for {subject || customObjective}
            </Typography>
            <Button
              variant="outlined"
              startIcon={<DownloadIcon sx={{ fontSize: 18 }} />}
              onClick={() =>
                downloadFile("csv", searchResults, "search_results.csv")
              }
              size="small"
              sx={{ py: 0.25, px: 1, fontSize: "0.8125rem" }}
            >
              Download
            </Button>
          </Box>

          <Typography
            variant="body2"
            color="text.secondary"
            sx={{ mb: 2, fontStyle: "italic" }}
          >
            Speaker turns ranked by how closely they match the search query.
          </Typography>

          <Box>
            <Stack spacing={2}>
              {searchResults.map((result, index) =>
                renderResult(result, index),
              )}
            </Stack>
          </Box>
        </Box>
      ) : (
        <Box sx={{ display: "flex", flexDirection: "row", gap: 8 }}>
          {/* Search Results */}
          <Box sx={{ flex: "1.5", minWidth: 0 }}>
            <Box
              sx={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                mb: 2,
              }}
            >
              <Typography variant="h2" component="h2" id="results">
                Search results for {subject || customObjective}
              </Typography>
              <Button
                variant="outlined"
                startIcon={<DownloadIcon sx={{ fontSize: 18 }} />}
                onClick={() =>
                  downloadFile("csv", searchResults, "search_results.csv")
                }
                size="small"
                sx={{ py: 0.25, px: 1, fontSize: "0.8125rem" }}
              >
                Download
              </Button>
            </Box>
            <Typography
              variant="body2"
              color="text.secondary"
              sx={{ mb: 2, fontStyle: "italic" }}
            >
              Speaker turns ranked by how closely they match the search query.
              These will be reranked when the analysis is complete.
            </Typography>

            <Box>
              <Stack spacing={2}>
                {(rerankedResults.length > 0
                  ? rerankedResults
                  : searchResults
                ).map((result, index) => renderResult(result, index))}
              </Stack>
            </Box>
          </Box>

          {/* Analysis */}
          <Box sx={{ flex: "1", minWidth: 0 }}>
            <Box
              sx={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                mb: 2,
              }}
            >
              <Typography variant="h2" component="h2" id="results">
                Analysis
              </Typography>
              {analysis && (
                <Button
                  variant="outlined"
                  startIcon={<DownloadIcon sx={{ fontSize: 18 }} />}
                  onClick={() =>
                    downloadFile(
                      "analysis",
                      analysis,
                      `analysis_${subject.replace(/[\\/:*?"<>|]+/g, "_")}.txt`,
                    )
                  }
                  size="small"
                  sx={{ py: 0.25, px: 1, fontSize: "0.8125rem" }}
                >
                  Download
                </Button>
              )}
            </Box>

            {isAnalysisLoading ? (
              <Box
                sx={{
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  py: 4,
                }}
              >
                <CircularProgress sx={{ mb: 2 }} />
                <Typography variant="body1" color="text.secondary">
                  Generating analysis...
                </Typography>
              </Box>
            ) : analysis ? (
              <Box
                className="analysis-content"
                sx={{
                  p: 2,
                  border: "1px solid #e0e0e0",
                  borderRadius: 1,
                  backgroundColor: "#fafafa",
                  "& strong": { fontWeight: "bold" },
                  "& em": { fontStyle: "italic" },
                  "& a": { color: "#007bff", textDecoration: "none" },
                  "& a:hover": { textDecoration: "underline" },
                  lineHeight: 1.6,
                }}
              >
                {parseMarkdown(analysis)}
              </Box>
            ) : null}
          </Box>
        </Box>
      )}
    </Container>
  );
};

export { ResultsSection };
