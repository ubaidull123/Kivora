import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import ActivityPage from "./routes/Activity";
import Artifacts from "./routes/Artifacts";
import AssistantPage from "./routes/Assistant";
import AssignmentDetail from "./routes/AssignmentDetail";
import Assignments from "./routes/Assignments";
import CalendarPage from "./routes/Calendar";
import CourseDetail from "./routes/CourseDetail";
import Courses from "./routes/Courses";
import Home from "./routes/Home";
import Help from "./routes/Help";
import NoteEditor from "./routes/NoteEditor";
import Notes from "./routes/Notes";
import NotFound from "./routes/NotFound";
import SearchPage from "./routes/Search";
import Settings from "./routes/Settings";
import SetupPage from "./routes/Setup";
import Upcoming from "./routes/Upcoming";
import Workspace from "./routes/Workspace";

const LandingPage = lazy(() => import("./routes/Landing"));

export default function App() {
  return (
    <Routes>
      <Route
        path="landing"
        element={
          <Suspense fallback={null}>
            <LandingPage />
          </Suspense>
        }
      />
      <Route element={<AppShell />}>
        <Route index element={<Home />} />
        <Route path="setup" element={<SetupPage />} />
        <Route path="courses" element={<Courses />} />
        <Route path="courses/:id" element={<CourseDetail />} />
        <Route path="assignments" element={<Assignments />} />
        <Route path="assignments/:id" element={<AssignmentDetail />} />
        <Route path="notes" element={<Notes />} />
        <Route path="notes/:id" element={<NoteEditor />} />
        <Route path="search" element={<SearchPage />} />
        <Route path="upcoming" element={<Upcoming />} />
        <Route path="calendar" element={<CalendarPage />} />
        <Route path="artifacts" element={<Artifacts />} />
        <Route path="workspaces/:workspaceId" element={<Workspace />} />
        <Route path="assistant" element={<AssistantPage />} />
        <Route path="activity" element={<ActivityPage />} />
        <Route path="settings" element={<Settings />} />
        <Route path="help" element={<Help />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
