import {
  Box,
  Checkbox,
  Chip,
  FormControl,
  FormControlLabel,
  Grid,
  InputLabel,
  MenuItem,
  Select,
  TextField,
} from "@mui/material";
import React from "react";

/**
 * Settings component for configuring search and analysis parameters.
 * Includes corpus selection, analysis scope, model selection, and date filtering.
 *
 * @param {Object} props - Component props
 * @param {Array} props.corpusInfo - Available corpus information
 * @param {Array} props.selectedCorpora - Currently selected corpora
 * @param {Function} props.onCorporaChange - Function to update selected corpora
 * @param {string} props.analysisInput - Current analysis input scope
 * @param {Function} props.onAnalysisInputChange - Function to update analysis input
 * @param {Array} props.inputScopes - Available input scope options
 * @param {string} props.model - Currently selected AI model
 * @param {Function} props.onModelChange - Function to update model
 * @param {Array} props.availableModels - Available AI models
 * @param {Array} props.dateRange - Date range filter [start, end]
 * @param {Function} props.onDateRangeChange - Function to update date range
 * @param {boolean} props.useDateRange - Whether date filtering is enabled
 * @param {Function} props.onUseDateRangeChange - Function to toggle date filtering
 * @returns {JSX.Element} The settings form
 */
const Settings = ({
  corpora,
  selectedCorpora,
  onCorporaChange,
  analysisInput,
  onAnalysisInputChange,
  inputScopes,
  model,
  onModelChange,
  availableModels,
  dateRange,
  onDateRangeChange,
  useDateRange,
  onUseDateRangeChange,
  restrictToHighlights,
  onRestrictToHighlightsChange,
}) => {
  /**
   * Formats a date object for use in HTML date input fields.
   *
   * @param {Date|string|null} date - Date to format
   * @returns {string} Date string in YYYY-MM-DD format or empty string
   */
  const formatDateForInput = (date) => {
    if (!date) return "";
    if (typeof date === "string") return date;
    return date.toISOString().split("T")[0];
  };

  /**
   * Parses a date string from HTML date input to Date object.
   *
   * @param {string} dateString - Date string in YYYY-MM-DD format
   * @returns {Date|null} Parsed Date object or null if invalid
   */
  const parseDateFromInput = (dateString) => {
    if (!dateString) return null;
    return new Date(dateString);
  };

  /**
   * Handles changes to the date range filter.
   *
   * @param {number} index - Index in date range array (0 for start, 1 for end)
   * @param {string} value - New date value
   * @returns {void}
   */
  const handleDateChange = (index, value) => {
    const newRange = dateRange ? [...dateRange] : [null, null];
    newRange[index] = parseDateFromInput(value);
    onDateRangeChange(newRange);
  };

  return (
    <Grid container spacing={3} sx={{ mb: 3 }}>
      <Grid item xs={12} md={3}>
        <FormControl fullWidth>
          <InputLabel>Data sets</InputLabel>
          <Select
            multiple
            value={selectedCorpora}
            onChange={(e) => onCorporaChange(e.target.value)}
            label="Data sets"
            renderValue={(selected) => (
              <Box sx={{ display: "flex", flexWrap: "wrap", gap: 0.5 }}>
                {selected.map((value) => (
                  <Chip key={value} label={value} size="small" />
                ))}
              </Box>
            )}
          >
            {Object.values(corpora)
              .filter((corpus) => corpus.available)
              .sort((a, b) => a.name.localeCompare(b.name))
              .map((corpus) => (
                <MenuItem key={corpus.name} value={corpus.name}>
                  {corpus.name}
                </MenuItem>
              ))}
          </Select>
        </FormControl>
      </Grid>

      <Grid item xs={12} md={3}>
        <FormControl fullWidth>
          <InputLabel>Which info goes into the analysis</InputLabel>
          <Select
            value={analysisInput}
            label="Which info goes into the analysis"
            onChange={(e) => onAnalysisInputChange(e.target.value)}
          >
            {inputScopes.map((scope) => (
              <MenuItem key={scope.value} value={scope.label}>
                {scope.label}
              </MenuItem>
            ))}
          </Select>
        </FormControl>
      </Grid>
      <Grid item xs={12} md={3}>
        <FormControlLabel
          control={
            <Checkbox
              checked={useDateRange}
              onChange={(e) => onUseDateRangeChange(e.target.checked)}
            />
          }
          label="Restrict by date"
        />
        <FormControlLabel
          control={
            <Checkbox
              checked={restrictToHighlights}
              onChange={(e) => onRestrictToHighlightsChange(e.target.checked)}
            />
          }
          label="Restrict to highlights"
        />
        {useDateRange && (
          <Box sx={{ mt: 2 }}>
            <TextField
              label="Start Date"
              type="date"
              value={formatDateForInput(dateRange?.[0])}
              onChange={(e) => handleDateChange(0, e.target.value)}
              fullWidth
              size="small"
              InputLabelProps={{ shrink: true }}
            />
            <TextField
              label="End Date"
              type="date"
              value={formatDateForInput(dateRange?.[1])}
              onChange={(e) => handleDateChange(1, e.target.value)}
              fullWidth
              size="small"
              sx={{ mt: 1 }}
              InputLabelProps={{ shrink: true }}
            />
          </Box>
        )}
      </Grid>
      <Grid item xs={12} md={3} minWidth={300}>
        {inputScopes.find((s) => s.label === analysisInput)?.value !==
          "search_only" && (
          <FormControl fullWidth>
            <InputLabel>Which AI model to use for analysis</InputLabel>
            <Select
              value={model}
              label="Which AI model to use for analysis"
              onChange={(e) => onModelChange(e.target.value)}
            >
              {availableModels.map((modelOption) => (
                <MenuItem key={modelOption.value} value={modelOption.label}>
                  {modelOption.label}
                </MenuItem>
              ))}
            </Select>
          </FormControl>
        )}
      </Grid>
    </Grid>
  );
};

export { Settings };
