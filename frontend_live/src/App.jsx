import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { RoadDamageProvider } from './context/RoadDamageContext';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { DashboardPage } from './pages/DashboardPage';
import { GpsMapPage } from './pages/GpsMapPage';
import { HistoryPage } from './pages/HistoryPage';
import { ImageAnalysisPage } from './pages/ImageAnalysisPage';
import { ReportsPage } from './pages/ReportsPage';
import { VideoAnalysisPage } from './pages/VideoAnalysisPage';

export default function App() {
  return (
    <RoadDamageProvider>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/image-analysis" element={<ImageAnalysisPage />} />
            <Route path="/video-analysis" element={<VideoAnalysisPage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/map" element={<GpsMapPage />} />
            <Route path="/analytics" element={<AnalyticsPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </RoadDamageProvider>
  );
}
