import { Box, Link, Typography } from "@mui/material";
import React from "react";

/**
 * Footer component that displays links to terms of service and feedback form.
 *
 * @returns {JSX.Element} The footer with external links
 */
const Footer = () => {
  return (
    <Box
      component="footer"
      sx={{
        mt: 4,
        py: 3,
        borderTop: 1,
        borderColor: "divider",
        textAlign: "center",
      }}
    >
      <Typography variant="body2" color="text.secondary">
        <Link
          href="https://docs.google.com/document/d/1A7ZjyVL39JTE0c3HbW6xixT76I79kqh-G6PsQeI6JAs/edit?usp=sharing"
          target="_blank"
          rel="noopener noreferrer"
          sx={{
            color: "primary.main",
            textDecoration: "none",
            "&:hover": {
              textDecoration: "underline",
            },
          }}
        >
          Terms
        </Link>
        {" | "}
        <Link
          href="mailto:help@cortico.ai?subject=Forage%20Bug%20Report"
          target="_blank"
          rel="noopener noreferrer"
          sx={{
            color: "primary.main",
            textDecoration: "none",
            "&:hover": {
              textDecoration: "underline",
            },
          }}
        >
          Report a Bug
        </Link>
      </Typography>
    </Box>
  );
};

export { Footer };
