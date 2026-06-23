import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Box,
  Link,
  Typography,
} from "@mui/material";

/**
 * Help section component that displays information about how Forage works.
 * Provides an expandable accordion with details about RAG search, capabilities, and limitations.
 *
 * @param {Object} props - Component props
 * @param {boolean} props.showHelp - Whether the help section is expanded
 * @param {Function} props.setShowHelp - Function to toggle help visibility
 * @returns {JSX.Element} The help section accordion
 */
function HelpSection({ showHelp, setShowHelp }) {
  return (
    <Accordion expanded={showHelp} onChange={() => setShowHelp(!showHelp)}>
      <AccordionSummary
        expandIcon={<ExpandMoreIcon />}
        aria-controls="help-content"
        id="help-header"
      >
        <Typography>How Forage Works</Typography>
      </AccordionSummary>
      <AccordionDetails>
        <Typography variant="h2" sx={{ mb: 2 }}>
          What is this?
        </Typography>
        <Typography variant="body2" sx={{ mb: 2 }}>
          This is a search engine that lets you ask deeper questions of Cortico
          conversations than you ordinarily would with keyword search. Your
          search query can be in natural language and can be concrete (such as
          &quot;jobs involving animals&quot;) or more abstract (such as
          &quot;themes of gentrification&quot;). In addition to a list of
          relevant speaker turns, an &quot;analysis&quot; (chatbot output with
          citations) will be produced that ties the speaker turns together to
          answer your question.
        </Typography>
        <Typography variant="h2" sx={{ mb: 2 }}>
          How does it work?
        </Typography>
        <Typography variant="body2" sx={{ mb: 2 }}>
          The system combines semantic search with large language models to help
          you explore Cortico conversations in more depth. Forage goes through
          four main stages when you ask a question:
        </Typography>
        <Box
          component="ol"
          sx={{
            typography: "body2",
            "& li::marker": { fontWeight: "bold" },
            "& li": { mb: 2 },
          }}
        >
          <li>
            <b>Retrieval</b>
            <br />
            When you submit a question, the system searches across your Cortico
            conversations to find those that are semantically similar to your
            question. This goes beyond keyword matching: the system looks for
            turns that are about the same ideas, even if they don&apos;t use the
            same words.
          </li>

          <li>
            <b>Selection</b>
            <br />
            The most relevant conversation excerpts are listed on the left,
            ranked by relevance. From these, the top set is selected to serve as
            input to the analysis stage.
          </li>

          <li>
            <b>LLM-generated analysis</b>
            <br />
            The selected conversation excerpts are then passed to a large
            language model, along with your original question and instructions
            on how to use the sources. The model generates an analysis that
            synthesizes information across multiple conversations and cites the
            specific conversation excerpts it relies on.
          </li>

          <li>
            <b>Re-ranking and presentation</b>
            <br />
            Finally, the system uses the analysis itself to refine how results
            are presented. Conversation excerpts that are cited more often in
            the analysis are given greater prominence, helping surface the
            conversations that are most useful for answering your
            question—especially for broader or more abstract questions.
          </li>
        </Box>
        <Typography variant="h2" sx={{ mb: 2 }}>
          Need a Step-by-Step Guide?
        </Typography>
        <Typography variant="body2" sx={{ mb: 2 }}>
          For step-by-step instructions on how to use this tool,{" "}
          <Link
            href="https://help.cortico.ai/hc/en-us/articles/38179883917847-How-can-I-use-Forage-to-understand-my-conversations"
            target="_blank"
            rel="noopener noreferrer"
          >
            check out this article
          </Link>{" "}
          on Cortico&apos;s helpdesk.
        </Typography>
      </AccordionDetails>
    </Accordion>
  );
}

export { HelpSection };
