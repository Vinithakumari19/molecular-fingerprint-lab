import { BackendStatusBanner } from './components/BackendStatusBanner'
import { ResultsPage } from './pages/ResultsPage'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppShell } from './components/layout/AppShell'
import { LabDataProvider, useLabData } from './context/LabDataContext'
import { ComparisonPage } from './pages/ComparisonPage'
import { DashboardPage } from './pages/DashboardPage'
import { HydrationAnalysisPage } from './pages/HydrationAnalysisPage'
import { LandingPage } from './pages/LandingPage'
import { MachineLearningLabPage } from './pages/MachineLearningLabPage'
import { MoleculeExplorerPage } from './pages/MoleculeExplorerPage'
import { SimulationWorkspacePage } from './pages/SimulationWorkspacePage'

function AppRoutes() {
  const { backendStatus, health, error, refresh } = useLabData()

  return (
    <AppShell
      backendStatus={backendStatus}
      moleculesLoaded={health?.molecules_loaded ?? null}
    >
      <BackendStatusBanner
        backendStatus={backendStatus}
        error={error}
        onRetry={refresh}
      />
      <Routes>
        <Route path="/results" element={<ResultsPage />} />
        <Route path="/" element={<LandingPage />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/molecules" element={<MoleculeExplorerPage />} />
        <Route path="/hydration" element={<HydrationAnalysisPage />} />
        <Route path="/compare" element={<ComparisonPage />} />
        <Route path="/ml-lab" element={<MachineLearningLabPage />} />
        <Route path="/simulations" element={<SimulationWorkspacePage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  )
}

export function App() {
  return (
    <BrowserRouter>
      <LabDataProvider>
        <AppRoutes />
      </LabDataProvider>
    </BrowserRouter>
  )
}

export default App
