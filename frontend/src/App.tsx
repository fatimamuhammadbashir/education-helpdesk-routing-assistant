import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AppShell } from './components/AppShell'
import { ToastProvider } from './components/ToastProvider'
import EventsPage from './pages/EventsPage'
import HowItWorksPage from './pages/HowItWorksPage'
import NotFound from './pages/NotFound'
import QueuePage from './pages/QueuePage'
import TicketPage from './pages/TicketPage'
import WorkspacePage from './pages/WorkspacePage'

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AppShell>
          <Routes>
            <Route path="/" element={<WorkspacePage />} />
            <Route path="/queue" element={<QueuePage />} />
            <Route path="/tickets/:ticketId" element={<TicketPage />} />
            <Route path="/events" element={<EventsPage />} />
            <Route path="/how-it-works" element={<HowItWorksPage />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </AppShell>
      </ToastProvider>
    </BrowserRouter>
  )
}
