import type { ReactElement } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/AppShell";
import { APP_PAGES } from "@/lib/pages";
import { AiDirectorPage } from "@/pages/AiDirectorPage";
import { AnalysisPage } from "@/pages/AnalysisPage";
import { AudioPage } from "@/pages/AudioPage";
import { AutoEditPage } from "@/pages/AutoEditPage";
import { BrollPage } from "@/pages/BrollPage";
import { CaptionsPage } from "@/pages/CaptionsPage";
import { ColourPage } from "@/pages/ColourPage";
import { ExportPage } from "@/pages/ExportPage";
import { HomePage } from "@/pages/HomePage";
import { ImportPage } from "@/pages/ImportPage";
import { MediaLibraryPage } from "@/pages/MediaLibraryPage";
import { MotionGraphicsPage } from "@/pages/MotionGraphicsPage";
import { MotorsportPage } from "@/pages/MotorsportPage";
import { MulticamPage } from "@/pages/MulticamPage";
import { NewProjectPage } from "@/pages/NewProjectPage";
import { PreviewPage } from "@/pages/PreviewPage";
import { ProjectsPage } from "@/pages/ProjectsPage";
import { QaPage } from "@/pages/QaPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { StubPage } from "@/pages/StubPage";
import { TimelinePage } from "@/pages/TimelinePage";
import { TranscriptionPage } from "@/pages/TranscriptionPage";
import { TransitionsPage } from "@/pages/TransitionsPage";

const SHELL_ROUTES: Record<string, ReactElement> = {
  "/": <HomePage />,
  "/settings": <SettingsPage />,
  "/projects": <ProjectsPage />,
  "/projects/new": <NewProjectPage />,
  "/import": <ImportPage />,
  "/media": <MediaLibraryPage />,
  "/analysis": <AnalysisPage />,
  "/transcription": <TranscriptionPage />,
  "/export": <ExportPage />,
  "/preview": <PreviewPage />,
  "/auto-edit": <AutoEditPage />,
  "/ai-director": <AiDirectorPage />,
  "/captions": <CaptionsPage />,
  "/color": <ColourPage />,
  "/audio": <AudioPage />,
  "/transitions": <TransitionsPage />,
  "/motion-graphics": <MotionGraphicsPage />,
  "/timeline": <TimelinePage />,
  "/broll": <BrollPage />,
  "/motorsport": <MotorsportPage />,
  "/multicam": <MulticamPage />,
  "/qa": <QaPage />,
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
