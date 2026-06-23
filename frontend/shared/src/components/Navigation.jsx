import { AppBar, Box, Button, Toolbar, Typography } from "@mui/material";

const Navigation = ({ user, onLogout, extraButtons = [] }) => {
  const title = "CCC Sandbox";
  const homeUrl = "/";
  const loginUrl = "/login";

  const roles = user?.roles ?? [];
  const isAdmin = roles.includes("admin") || roles.includes("super_admin");

  return (
    <AppBar position="fixed" sx={{ width: "100%" }}>
      <Toolbar>
        <Typography
          variant="h6"
          component="a"
          href={homeUrl}
          sx={{ textDecoration: "none", color: "inherit" }}
        >
          {title}
        </Typography>
        <Box sx={{ flex: 1 }} />
        {extraButtons}
        {user ? (
          <>
            <Typography sx={{ mr: 2 }}>{user.email}</Typography>
            {isAdmin && (
              <Button
                color="inherit"
                component="a"
                href="/admin"
                sx={{ mr: 1 }}
              >
                Admin
              </Button>
            )}
            <Button color="inherit" onClick={onLogout}>
              Logout
            </Button>
          </>
        ) : (
          <Button color="inherit" component="a" href={loginUrl}>
            Login
          </Button>
        )}
      </Toolbar>
    </AppBar>
  );
};

export { Navigation };
