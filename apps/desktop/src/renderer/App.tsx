import type { ReactElement } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/AppShell";
import { APP_PAGES } from "@/lib/pages";
import { AnalysisPage } from "@/pages/AnalysisPage";
import { ExportPage } from "@/pages/ExportPage";
import { HomePage } from "@/pages/HomePage";
import { ImportPage } from "@/pages/ImportPage";
import { MediaLibraryPage } from "@/pages/MediaLibraryPage";
import { NewProjectPage } from "@/pages/NewProjectPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { StubPage } from "@/pages/StubPage";
import { TranscriptionPage } from "@/pages/TranscriptionPage";

const SHELL_ROUTES: Record<string, ReactElement> = {
  "/": <HomePage />,
  "/settings": <SettingsPage />,
  "/projects/new": <NewProjectPage />,
  "/import": <ImportPage />,
  "/media": <MediaLibraryPage />,
  "/analysis": <AnalysisPage />,
  "/transcription": <TranscriptionPage />,
  "/export": <ExportPage />,
};

export function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        {APP_PAGES.map((page) => (
          <Route
            key={page.id}
            index={page.path === "/"}
            path={page.path === "/" ? undefined : page.path.replace(/^\//, "")}
            element={SHELL_ROUTES[page.path] ?? <StubPage />}
          />
        ))}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
