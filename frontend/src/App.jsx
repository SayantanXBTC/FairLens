import { Routes, Route, Navigate } from 'react-router-dom'
import DomainSelector from './pages/DomainSelector.jsx'
import UploadPage from './pages/UploadPage.jsx'
import Dashboard from './pages/Dashboard.jsx'
import HistoryPage from './pages/HistoryPage.jsx'

export default function App() {
  return (
    <Routes>
      <Route path="/"                    element={<DomainSelector />} />
      <Route path="/upload/:domain"      element={<UploadPage />} />
      <Route path="/dashboard/:auditId"  element={<Dashboard />} />
      <Route path="/history"             element={<HistoryPage />} />
      <Route path="*"                    element={<Navigate to="/" replace />} />
    </Routes>
  )
}
