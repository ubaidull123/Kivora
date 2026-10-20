import { Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import Artifacts from "./routes/Artifacts";
import Home from "./routes/Home";
import NotFound from "./routes/NotFound";
import Settings from "./routes/Settings";

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Home />} />
        <Route path="artifacts" element={<Artifacts />} />
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
