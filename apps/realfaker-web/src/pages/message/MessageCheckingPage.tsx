import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useFlowContext } from '../../context/FlowContext';
import { runContentCheckWithPolling } from '../../features/content-check/api';
import { mapContentCheckResult } from '../../features/content-check/mapper';

function MessageCheckingPage() {
  const navigate = useNavigate();
  const {
    messageImage,
    setMessageResult,
  } = useFlowContext();

  useEffect(() => {
    async function runCheck() {
      if (!messageImage) {
        navigate('/message/input');
        return;
      }

      try {
        const apiResult = await runContentCheckWithPolling(messageImage, 'TW', 'zh-TW');
        const mapped = mapContentCheckResult(apiResult);

        setMessageResult(mapped);
        navigate('/message/result');
      } catch (error) {
        console.error('content check failed:', error);

        setMessageResult({
          kind: 'unknown',
          heroTitle: 'We could not verify this screenshot',
          heroSubtitle: 'The checking service is temporarily unavailable.',
          cardTitle: 'No reliable result yet',
          cardDescription: 'Please try again later.',
          bullets: ['The request may have timed out or failed'],
          raw: error,
        });

        navigate('/message/result');
      }
    }

    runCheck();
  }, [messageImage, navigate, setMessageResult]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#f3f4f6]">
      <div className="w-full max-w-[420px] px-6 text-center">
        <div className="text-[40px]">🔍</div>
        <h1 className="mt-6 text-[24px] font-semibold text-[#444b57]">
          Checking screenshot...
        </h1>
        <p className="mt-4 text-[16px] leading-7 text-[#5b6472]">
          Please wait while we analyze the screenshot.
        </p>
      </div>
    </div>
  );
}

export default MessageCheckingPage;