import AppLayout from "./AppLayout";
import ReviewPackagePage from "./rev/ReviewPackagePage";
import PackageListPage from "./rev/ReviewPackageListPage";

function App() {
  const reviewId = new URLSearchParams(window.location.search).get("review");
  return (
    <AppLayout>
      {reviewId ? (
        <ReviewPackagePage />
      ) : (
        <PackageListPage
          onOpen={(id) => {
            window.location.href = `/?review=${encodeURIComponent(id)}`;
          }}
        />
      )}
    </AppLayout>
  );
}

export default App;
