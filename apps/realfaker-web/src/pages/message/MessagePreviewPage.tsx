import { useNavigate } from 'react-router-dom';
import { useFlowContext } from '../../context/FlowContext';
import ProgressHeader from '../../components/common/ProgressHeader';

function MessagePreviewPage() {
  const navigate = useNavigate();
  const { messageImagePreviewUrl } = useFlowContext();

  if (!messageImagePreviewUrl) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#f3f4f6]">
        <button
          type="button"
          onClick={() => navigate('/message/input')}
          className="rounded-full bg-[#2563eb] px-6 py-3 text-white"
        >
          Go back
        </button>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex justify-center bg-[#f3f4f6]">
      <div className="flex min-h-screen w-full max-w-[420px] flex-col bg-[#f3f4f6] px-6 pt-8 pb-6">
        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={() => navigate('/message/input')}
            className="flex h-10 w-10 items-center justify-center text-[#6b7280] transition-opacity duration-200 hover:opacity-70"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-7 w-7"
            >
              <path d="m15 18-6-6 6-6" />
            </svg>
          </button>

          <ProgressHeader progress={80} />

          <button
            type="button"
            onClick={() => navigate('/')}
            className="flex h-10 w-10 items-center justify-center text-[#6b7280] transition-opacity duration-200 hover:opacity-70"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-7 w-7"
            >
              <path d="M18 6 6 18" />
              <path d="m6 6 12 12" />
            </svg>
          </button>
        </div>

        <div className="mt-14">
          <h1 className="text-[23px] font-semibold leading-6 text-[#444b57]">
            圖片內容是否正確？
          </h1>
        </div>

        <div className="mt-10 overflow-hidden rounded-[12px] bg-black">
          <img
            src={messageImagePreviewUrl}
            alt="Message screenshot preview"
            className="w-full object-contain"
          />
        </div>

        <div className="mt-auto pt-10">
          <button
            type="button"
            onClick={() => navigate('/message/checking')}
            className="w-full rounded-[8px] bg-[#2a9d8f] py-5 text-center text-[18px] font-medium text-white"
          >
            檢測
          </button>
        </div>
      </div>
    </div>
  );
}

export default MessagePreviewPage;