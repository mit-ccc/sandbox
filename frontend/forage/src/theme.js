import { createTheme } from "@mui/material/styles";

const theme = createTheme({
  palette: {
    primary: {
      main: "#007bff",
    },
    secondary: {
      main: "#28a745",
    },
    background: {
      default: "#ffffff",
      paper: "#ffffff",
    },
    text: {
      primary: "#333333",
      secondary: "#666666",
    },
  },
  typography: {
    fontFamily:
      '"Roboto", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
    fontSize: 18,
    fontWeight: 500,
    h1: {
      fontFamily: "Futura",
      fontSize: "2.5rem",
      fontWeight: 500,
      fontVariant: "small-caps",
      color: "#333333",
    },
    h2: {
      fontFamily: "Jost",
      fontSize: "30px",
      fontWeight: 500,
      color: "#333333",
    },
    h3: {
      fontSize: "1.5rem",
      fontWeight: 500,
      color: "#333333",
    },
    h4: {
      fontSize: "1.25rem",
      fontWeight: 500,
      color: "#333333",
    },
    h5: {
      fontSize: "1.1rem",
      fontWeight: 500,
      color: "#333333",
    },
    h6: {
      fontSize: "1rem",
      fontWeight: 500,
      color: "#333333",
    },
    body1: {
      fontFamily: "Roboto, sans-serif",
      fontSize: 18,
      fontWeight: 500,
      lineHeight: 1.6,
    },
    body2: {
      fontSize: 16,
      fontWeight: 500,
      lineHeight: 1.6,
    },
    button: {
      fontSize: 18,
      fontWeight: 500,
      textTransform: "none",
    },
  },
  spacing: 8,
  components: {
    MuiAccordion: {
      styleOverrides: {
        root: {
          marginBottom: 16,
          border: "1px solid #ddd",
          borderRadius: 4,
          boxShadow: "none",
          "&:before": {
            display: "none",
          },
        },
      },
    },
    MuiAccordionSummary: {
      styleOverrides: {
        root: {
          background: "#f8f9fa",
          borderRadius: 4,
          padding: "10px 15px",
          "&:hover": {
            background: "#e9ecef",
          },
        },
        content: {
          margin: 0,
          "&.Mui-expanded": {
            margin: 0,
          },
        },
        expandIconWrapper: {
          color: "#666",
        },
      },
    },
    MuiAccordionDetails: {
      styleOverrides: {
        root: {
          padding: 15,
          background: "white",
          borderTop: "1px solid #ddd",
          "& .MuiTypography-root": {
            marginBottom: 10,
            lineHeight: 1.6,
            "&:last-child": {
              marginBottom: 0,
            },
          },
        },
      },
    },
    MuiButton: {
      styleOverrides: {
        root: {
          borderRadius: 4,
          textTransform: "none",
          fontWeight: 500,
        },
        contained: {
          backgroundColor: "#28a745",
          "&:hover": {
            backgroundColor: "#218838",
          },
          "&:disabled": {
            backgroundColor: "#6c757d",
          },
        },
        outlined: {
          borderColor: "#17a2b8",
          color: "#17a2b8",
          "&:hover": {
            backgroundColor: "rgba(23, 162, 184, 0.04)",
          },
        },
      },
    },
    MuiTextField: {
      styleOverrides: {
        root: {
          "& .MuiOutlinedInput-root": {
            borderRadius: 4,
            "&:hover .MuiOutlinedInput-notchedOutline": {
              borderColor: "#007bff",
            },
            "&.Mui-focused .MuiOutlinedInput-notchedOutline": {
              borderColor: "#007bff",
            },
          },
        },
      },
    },
    MuiFormControl: {
      styleOverrides: {
        root: {
          "& .MuiOutlinedInput-root": {
            borderRadius: 4,
            "&:hover .MuiOutlinedInput-notchedOutline": {
              borderColor: "#007bff",
            },
            "&.Mui-focused .MuiOutlinedInput-notchedOutline": {
              borderColor: "#007bff",
            },
          },
        },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: {
          borderRadius: 4,
          "&:hover": {
            boxShadow: "0 2px 8px rgba(0, 0, 0, 0.1)",
          },
        },
      },
    },
    MuiChip: {
      styleOverrides: {
        root: {
          borderRadius: 12,
        },
      },
    },
    MuiPaper: {
      styleOverrides: {
        root: {
          borderRadius: 4,
        },
      },
    },
    MuiAppBar: {
      styleOverrides: {
        root: {
          borderBottom: "1px solid #e9ecef",
        },
      },
    },
    MuiContainer: {
      styleOverrides: {
        root: {
          paddingLeft: 32,
          paddingRight: 32,
        },
      },
    },
  },
});

export { theme };
