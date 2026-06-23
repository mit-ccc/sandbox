import {
  Card,
  CardActionArea,
  CardContent,
  Container,
  Grid,
  Link,
  Typography,
} from "@mui/material";
import { useQuery } from "@tanstack/react-query";
import { Navigate } from "react-router-dom";
import { apiBaseUrl } from "../config";

const Dashboard = ({ authProps }) => {
  const {
    isLoading,
    error,
    data: applications,
  } = useQuery({
    queryKey: ["applications"],
    queryFn: () =>
      fetch(`${apiBaseUrl}/applications/applications`).then((res) =>
        res.json(),
      ),
  });

  if (!authProps?.isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (isLoading) return "Loading...";

  if (error) return "An error has occurred: " + error.message;

  return (
    <Container
      maxWidth="xl"
      sx={{
        mt: 4,
        mb: 4,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
      }}
    >
      <Typography
        variant="h4"
        component="h1"
        gutterBottom
        mb={4}
        textAlign="center"
      >
        Welcome to the MIT CCC Sandbox
      </Typography>
      <Typography variant="body1" gutterBottom sx={{ px: 14, pb: 5 }}>
        This is a space to explore and test new prototypes from MIT&apos;s
        Center for Constructive Communication. These tools are experimental, so
        you may occasionally encounter bugs or incomplete features. Need help or
        want to share feedback? Contact us at{" "}
        <Link href="mailto:help@cortico.ai">help@cortico.ai</Link>.
      </Typography>
      <Grid container spacing={3} justifyContent="center" maxWidth="1600px">
        {applications.map((app) => (
          <Grid item xs={12} sm={10} md={8} lg={6} key={app.id}>
            <Card
              sx={{
                height: "100%",
                width: "100%",
                maxWidth: "800px",
                margin: "0 auto",
              }}
            >
              <CardActionArea
                href={app.url}
                sx={{
                  height: "100%",
                  width: "100%",
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "stretch",
                }}
              >
                <CardContent
                  sx={{
                    flexGrow: 1,
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "center",
                    padding: "2rem",
                    paddingTop: "1rem",
                  }}
                >
                  <Typography
                    variant="h5"
                    component="h2"
                    sx={{
                      textAlign: "center",
                      width: "100%",
                      padding: "1rem 0",
                    }}
                  >
                    {app.name}
                  </Typography>
                  <Typography
                    sx={{
                      textAlign: "center",
                      width: "100%",
                    }}
                  >
                    Click to access {app.name}
                  </Typography>
                </CardContent>
              </CardActionArea>
            </Card>
          </Grid>
        ))}
      </Grid>
    </Container>
  );
};

export { Dashboard };
