import SearchIcon from "@mui/icons-material/Search";
import {
  Box,
  Button,
  CircularProgress,
  FormControl,
  InputLabel,
  MenuItem,
  Select,
  TextField,
} from "@mui/material";
import React from "react";

/**
 * Search form component that allows users to specify search objectives and subjects.
 * Provides predefined objectives or custom objective input.
 *
 * @param {Object} props - Component props
 * @param {string} props.objective - Selected objective key
 * @param {Function} props.setObjective - Function to update objective
 * @param {string} props.subject - Subject text for predefined objectives
 * @param {Function} props.setSubject - Function to update subject
 * @param {string} props.customObjective - Custom objective text
 * @param {Function} props.setCustomObjective - Function to update custom objective
 * @param {boolean} props.isLoading - Whether search is in progress
 * @param {Function} props.handleSearch - Function to execute search
 * @param {Array} props.selectedCorpora - Currently selected corpora
 * @param {Object} props.CORPORA - Available corpora data
 * @param {Object} props.OBJECTIVES - Available objective definitions
 * @returns {JSX.Element} The search form
 */
const SearchForm = ({
  objective,
  setObjective,
  subject,
  setSubject,
  customObjective,
  setCustomObjective,
  isLoading,
  handleSearch,
  OBJECTIVES,
}) => {
  return (
    <>
      <Box
        sx={{ display: "flex", flexDirection: "row", gap: 2, flexWrap: "wrap" }}
      >
        <Box sx={{ flex: "1 1 300px", minWidth: 0 }}>
          <FormControl fullWidth>
            <InputLabel>What is your objective?</InputLabel>
            <Select
              value={objective}
              onChange={(e) => setObjective(e.target.value)}
              label="What is your objective?"
            >
              {Object.keys(OBJECTIVES).map((obj) => (
                <MenuItem key={obj} value={obj}>
                  {OBJECTIVES[obj].display}
                </MenuItem>
              ))}
            </Select>
          </FormControl>
        </Box>

        <Box sx={{ flex: "1 1 300px", minWidth: 0 }}>
          <TextField
            fullWidth
            label={
              objective === "other"
                ? "Enter your custom objective and subject area here."
                : "What is your subject?"
            }
            value={objective === "other" ? customObjective : subject}
            onChange={(e) =>
              objective === "other"
                ? setCustomObjective(e.target.value)
                : setSubject(e.target.value)
            }
            placeholder={
              objective === "other"
                ? "Please enter a full sentence describing what you want..."
                : "Enter a short description of the topic..."
            }
            variant="outlined"
          />
        </Box>
      </Box>

      <Box sx={{ mt: 2, textAlign: "center" }}>
        <Button
          variant="contained"
          size="large"
          onClick={handleSearch}
          disabled={isLoading || (!subject.trim() && !customObjective.trim())}
          startIcon={
            isLoading ? (
              <CircularProgress size={20} color="inherit" />
            ) : (
              <SearchIcon />
            )
          }
          sx={{ minWidth: 200 }}
        >
          {isLoading ? "Searching..." : "Click to Search"}
        </Button>
      </Box>
    </>
  );
};

export { SearchForm };
