import { LoginForm } from "@ccc-sandbox/shared";
import { Container, Typography } from "@mui/material";
import { Navigate } from "react-router-dom";

const LoginPage = ({ authProps }) => {
  if (authProps?.isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  return (
    <Container maxWidth="sm" sx={{ mt: 8 }}>
      <Typography variant="h4" component="h1" align="center" gutterBottom>
        Sign in to your account
      </Typography>
      <LoginForm onSuccess={() => console.log("Login successful")} />
    </Container>
  );
};

export { LoginPage };
