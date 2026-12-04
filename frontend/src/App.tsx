import AppLayout from "./AppLayout";
import ReviewPackagePage from "./rev/ReviewPackagePage";
import JiraDashboardPage from "./rev/JiraDashboardPage";
import PackageListPage from "./rev/ReviewPackageListPage";

function App() {
  const reviewId = new URLSearchParams(window.location.search).get("review");
  const showPackages =
    new URLSearchParams(window.location.search).get("packages") === "1";
  return (
    <AppLayout>
      {reviewId ? (
        <ReviewPackagePage />
      ) : showPackages ? (
        <PackageListPage
          onOpen={(id) => {
            window.location.href = `/?review=${encodeURIComponent(id)}`;
          }}
        />
      ) : (
        <JiraDashboardPage
          onCreated={(id) => {
            window.location.href = `/?review=${encodeURIComponent(id)}`;
          }}
        />
      )}
    </AppLayout>
  );
}

export default App;
