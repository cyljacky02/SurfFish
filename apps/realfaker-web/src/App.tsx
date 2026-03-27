import { BrowserRouter, Routes, Route } from 'react-router-dom';
import HomePage from './pages/shared/HomePage';
import IntroPage from './pages/shared/IntroPage';
import CheckTypePage from './pages/shared/CheckTypePage';

import MessageSourcePage from './pages/message/MessageSourcePage';
import MessageInputPage from './pages/message/MessageInputPage';
import MessagePreviewPage from './pages/message/MessagePreviewPage';
import MessageCheckingPage from './pages/message/MessageCheckingPage';
import MessageResultPage from './pages/message/MessageResultPage';

import NumberSourcePage from './pages/number/NumberSourcePage';
import NumberInputPage from './pages/number/NumberInputPage';
import NumberResultPage from './pages/number/NumberResultPage';

import WebsiteInputPage from './pages/website/WebsiteInputPage';
import WebsiteResultPage from './pages/website/WebsiteResultPage';

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/intro" element={<IntroPage />} />
        <Route path="/check-type" element={<CheckTypePage />} />

        <Route path="/message/source" element={<MessageSourcePage />} />
        <Route path="/message/input" element={<MessageInputPage />} />
        <Route path="/message/preview" element={<MessagePreviewPage />} />
        <Route path="/message/checking" element={<MessageCheckingPage />} />
        <Route path="/message/result" element={<MessageResultPage />} />

        <Route path="/number/source" element={<NumberSourcePage />} />
        <Route path="/number/input" element={<NumberInputPage />} />
        <Route path="/number/result" element={<NumberResultPage />} />

        <Route path="/website/input" element={<WebsiteInputPage />} />
        <Route path="/website/result" element={<WebsiteResultPage />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;