import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/AppShell";
import { APP_PAGES } from "@/lib/pages";
import { HomePage } from "@/pages/HomePage";
import { SettingsPage } from "@/pages/SettingsPage";
import { StubPage } from "@/pages/StubPage";

export function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<HomePage />} />
        <Route path="settings" element={<SettingsPage />} />
        {APP_PAGES.filter(
          (p) => p.path !== "/" && p.path !== "/settings",
        ).map((page) => (
          <Route
            key={page.id}
            path={page.path.replace(/^\//, "")}
            element={<StubPage />}
          />
        ))}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
