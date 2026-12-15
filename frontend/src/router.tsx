import type { ReactNode } from "react";
import { createBrowserRouter } from "react-router";
import { useMe } from "./api/auth";
import { Loading } from "./components/Feedback";
import { GuestOnly, RequireAuth } from "./components/Guards";
import { Layout } from "./components/Layout";
import { AccountPage, TwoFactorRequiredPage } from "./pages/AccountPage";
import { AdminAuditPage, AdminUsersPage } from "./pages/admin/AdminPage";
import { AdminUserPage } from "./pages/admin/AdminUserPage";
import { CheckEmailPage, ForgotPasswordPage, ResetPasswordPage, VerifyEmailPage } from "./pages/auth/EmailPages";
import { LoginPage } from "./pages/auth/LoginPage";
import { SignupPage } from "./pages/auth/SignupPage";
import { BusinessPage } from "./pages/BusinessPage";
import { HomePage } from "./pages/HomePage";
import { NewBusinessPage } from "./pages/NewBusinessPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { WelcomePage } from "./pages/WelcomePage";

/** The front page: your businesses when logged in, an introduction when not. */
function Front() {
  const me = useMe();
  if (me.isPending) return <Loading />;
  return me.data ? (
    <RequireAuth>
      <HomePage />
    </RequireAuth>
  ) : (
    <WelcomePage />
  );
}

const auth = (page: ReactNode) => <RequireAuth>{page}</RequireAuth>;
const admin = (page: ReactNode) => <RequireAuth admin>{page}</RequireAuth>;
const guest = (page: ReactNode) => <GuestOnly>{page}</GuestOnly>;

export const routes = [
  {
    path: "/",
    element: <Layout />,
    errorElement: <Layout crashed />,
    // Shown for the moment a lazily loaded page is fetched on first visit.
    hydrateFallbackElement: <div />,
    children: [
      { index: true, element: <Front /> },
      { path: "login", element: guest(<LoginPage />) },
      { path: "signup", element: guest(<SignupPage />) },
      { path: "forgot-password", element: guest(<ForgotPasswordPage />) },
      { path: "check-email", element: <CheckEmailPage /> },
      { path: "verify-email", element: <VerifyEmailPage /> },
      { path: "reset-password", element: <ResetPasswordPage /> },
      { path: "account", element: auth(<AccountPage />) },
      { path: "account/two-factor", element: auth(<TwoFactorRequiredPage />) },
      { path: "admin", element: admin(<AdminUsersPage />) },
      { path: "admin/audit", element: admin(<AdminAuditPage />) },
      { path: "admin/users/:userId", element: admin(<AdminUserPage />) },
      { path: "new", element: auth(<NewBusinessPage />) },
      { path: "businesses/:businessId", element: auth(<BusinessPage />) },
      {
        path: "simulations/:simulationId",
        // Charts are only needed here, so they load with this page.
        lazy: async () => {
          const { SimulationPage } = await import("./pages/SimulationPage");
          return { element: auth(<SimulationPage />) };
        },
      },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
];

export const router = createBrowserRouter(routes);
