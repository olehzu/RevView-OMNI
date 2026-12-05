import { useState } from "react";
import AppLayout from "./AppLayout";
import AuthGate from "./auth/AuthGate";
import ReviewCreationPage from "./rev/ReviewCreationPage";
import ReviewPackagePage from "./rev/ReviewPackagePage";
import TicketDashboard from "./rev/TicketDashboard";
import { initialReviewId, type ReviewPackage } from "./rev/reviewPackage";
import type { JiraTicket } from "./rev/tickets";

function Workspace() {
  const [screen, setScreen] = useState<"dashboard" | "create" | "package">(
    () => (initialReviewId(window.location.search) ? "package" : "dashboard"),
  );
  const [selectedTicket, setSelectedTicket] = useState<JiraTicket | null>(null);
  const [createdReview, setCreatedReview] = useState<ReviewPackage | null>(
    null,
  );

  function showDashboard() {
    setSelectedTicket(null);
    setCreatedReview(null);
    window.history.replaceState({}, "", window.location.pathname);
    setScreen("dashboard");
  }

  function showPackage(pkg: ReviewPackage) {
    setCreatedReview(pkg);
    window.history.replaceState(
      {},
      "",
      `${window.location.pathname}?review=${encodeURIComponent(pkg.review_id)}`,
    );
    setScreen("package");
  }

  return (
    <AppLayout>
      {screen === "dashboard" && (
        <TicketDashboard
          onReview={(ticket) => {
            setSelectedTicket(ticket);
            setScreen("create");
          }}
        />
      )}
      {screen === "create" && selectedTicket && (
        <ReviewCreationPage
          ticket={selectedTicket}
          onBack={showDashboard}
          onCreated={showPackage}
        />
      )}
      {screen === "package" && (
        <ReviewPackagePage
          openReviewId={createdReview?.review_id}
          autoAssemble={createdReview !== null}
          onBackToDashboard={showDashboard}
        />
      )}
    </AppLayout>
  );
}

export default function App() {
  return (
    <AuthGate>
      <Workspace />
    </AuthGate>
  );
}
