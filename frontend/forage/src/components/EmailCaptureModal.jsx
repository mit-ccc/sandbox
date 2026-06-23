import CloseIcon from "@mui/icons-material/Close";
import {
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  TextField,
  Typography,
} from "@mui/material";
import React from "react";
import { captureEmailAPI } from "../utils/api";
import { handleApiError } from "../utils/errorHandler";

function EmailCaptureModal({ isOpen, onClose }) {
  const [email, setEmail] = React.useState("");
  const [error, setError] = React.useState("");
  const [submitted, setSubmitted] = React.useState(false);

  const validateEmail = (value) => {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!value.trim()) return "Email is required.";
    if (!emailRegex.test(value)) return "Please enter a valid email.";
    return "";
  };

  const handleSubmit = async () => {
    const validationError = validateEmail(email);
    if (validationError) {
      setError(validationError);
      return;
    }

    try {
      await captureEmailAPI(email);
      setSubmitted(true);
    } catch (error) {
      const errorMessage = handleApiError(
        error,
        "Failed to submit email. Please try again.",
      );
      setError(errorMessage);
    }
  };

  return (
    <Dialog
      open={isOpen}
      onClose={onClose}
      maxWidth="xs"
      PaperProps={{
        sx: {
          width: "400px",
          maxWidth: "90vw",
        },
      }}
    >
      <IconButton
        aria-label="close"
        onClick={onClose}
        sx={{
          position: "absolute",
          right: 8,
          top: 8,
          color: (theme) => theme.palette.grey[500],
        }}
      >
        <CloseIcon />
      </IconButton>
      <DialogTitle sx={{ m: 0, p: 2, pr: 6 }}>
        {submitted ? "" : "Please enter your email to use Forage:"}
      </DialogTitle>

      <DialogContent>
        {submitted ? (
          <Typography variant="h6" sx={{ py: 2 }}>
            Thank you for sharing your email!
          </Typography>
        ) : (
          <>
            <TextField
              autoFocus
              margin="dense"
              label="Email Address"
              type="email"
              fullWidth
              variant="outlined"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                if (error) setError("");
              }}
              error={Boolean(error)}
              helperText={error}
            />
          </>
        )}
      </DialogContent>

      {!submitted && (
        <DialogActions>
          <Button onClick={handleSubmit} variant="contained">
            Submit
          </Button>
        </DialogActions>
      )}
    </Dialog>
  );
}

export { EmailCaptureModal };
