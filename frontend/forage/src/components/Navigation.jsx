import { Box, Button } from "@mui/material";
import React from "react";

/**
 * Navigation component for switching between main pages (Search and Dataset Editor).
 * Only visible for authenticated users.
 *
 * @param {Object} props - Component props
 * @param {boolean} props.isAuthenticated - Whether user is authenticated
 * @param {string} props.currentPage - Current active page ('search' or 'admin')
 * @param {Function} props.onPageChange - Function to handle page changes
 * @returns {JSX.Element|null} The navigation buttons or null if not authenticated
 */
const Navigation = ({ isAuthenticated, currentPage, onPageChange }) => {
  if (!isAuthenticated) return null;

  return (
    <Box
      sx={{ mb: 2, display: "flex", flex: 1, gap: 2, minWidth: "max-content" }}
    >
      <Button
        variant={currentPage === "search" ? "contained" : "outlined"}
        onClick={() => onPageChange("search")}
        size="small"
      >
        Search & Analyze
      </Button>
      <Button
        variant={currentPage === "admin" ? "contained" : "outlined"}
        onClick={() => onPageChange("admin")}
        size="small"
      >
        Dataset Editor
      </Button>
    </Box>
  );
};

export { Navigation };
