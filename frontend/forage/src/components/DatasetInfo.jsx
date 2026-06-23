import ExpandMore from "@mui/icons-material/ExpandMore";
import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Box,
  Chip,
  CircularProgress,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from "@mui/material";
import React from "react";

/**
 * Displays information about available datasets/corpora in an expandable accordion.
 * Shows a table with corpus details including conversation counts, date ranges, and availability.
 *
 * @param {Object} props - Component props
 * @param {Array} props.corpusInfo - Array of corpus information objects
 * @param {boolean} props.isLoading - Whether corpus info is currently loading
 * @returns {JSX.Element} The dataset information accordion
 */
const DatasetInfo = ({ corpora, isLoading }) => {
  return (
    <Accordion sx={{ mb: 3 }}>
      <AccordionSummary expandIcon={<ExpandMore />}>
        <Typography variant="h6">Data Set Information</Typography>
      </AccordionSummary>
      <AccordionDetails>
        <Typography variant="body2" sx={{ mb: 2 }}>
          Here are details about the data sets available in Forage. You can
          select them for your query in the &quot;Choose corpora and
          settings&quot; expander below. Note that you may not have access to
          all of these corpora.
        </Typography>

        {isLoading ? (
          // Render loading circle if loading
          <Box
            sx={{
              display: "flex",
              justifyContent: "center",
              alignItems: "center",
              py: 4,
            }}
          >
            <CircularProgress />
          </Box>
        ) : (
          // Render table if not loading
          <TableContainer component={Paper} sx={{ maxHeight: 400 }}>
            <Table stickyHeader size="small">
              <TableHead>
                <TableRow>
                  <TableCell sx={{ fontWeight: "bold" }}>
                    Collection Name
                  </TableCell>
                  <TableCell sx={{ fontWeight: "bold" }}>
                    Number of Conversations
                  </TableCell>
                  <TableCell sx={{ fontWeight: "bold" }}>
                    Earliest Conversation
                  </TableCell>
                  <TableCell sx={{ fontWeight: "bold" }}>
                    Latest Conversation
                  </TableCell>
                  <TableCell sx={{ fontWeight: "bold" }}>Status</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {Object.values(corpora)
                  .sort((a, b) => a.name.localeCompare(b.name))
                  .map((corpus, index) => (
                    <TableRow key={index} hover>
                      <TableCell>{corpus.name}</TableCell>
                      <TableCell>{corpus.conversationCount}</TableCell>
                      <TableCell>{corpus.earliestConversation}</TableCell>
                      <TableCell>{corpus.latestConversation}</TableCell>
                      <TableCell>
                        <Stack
                          direction="row"
                          spacing={1}
                          justifyContent="space-between"
                        >
                          <Chip
                            label={
                              corpus.available ? "Available" : "Not available"
                            }
                            color={corpus.available ? "success" : "error"}
                            size="small"
                            variant="outlined"
                          />
                        </Stack>
                      </TableCell>
                    </TableRow>
                  ))}
              </TableBody>
            </Table>
          </TableContainer>
        )}
      </AccordionDetails>
    </Accordion>
  );
};

export { DatasetInfo };
