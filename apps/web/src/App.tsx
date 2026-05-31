import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { ProjectDetail } from "./pages/ProjectDetail";
import { ProjectList, ProjectNew } from "./pages/Projects";

const queryClient = new QueryClient();

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <div className="layout">
          <header>
            <Link to="/" className="logo">
              NALOGRF
            </Link>
            <span className="tagline">НДФЛ по крипте (РФ)</span>
          </header>
          <main>
            <Routes>
              <Route path="/" element={<ProjectList />} />
              <Route path="/projects/new" element={<ProjectNew />} />
              <Route path="/projects/:id" element={<ProjectDetail />} />
            </Routes>
          </main>
        </div>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
