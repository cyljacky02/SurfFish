import { useNavigate } from 'react-router-dom';
import ProgressHeader from '../../components/common/ProgressHeader';

function MessageSourcePage() {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen flex justify-center bg-[#f3f4f6]">
      <div className="flex min-h-screen w-full max-w-[420px] flex-col bg-[#f3f4f6] px-6 pt-8 pb-6">
        {/* top bar */}
        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={() => navigate('/check-type')}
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

          <ProgressHeader progress={40} />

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

        {/* title */}
        <div className="mt-14">
          <h1 className="text-[23px] font-semibold leading-6 text-[#444b57]">
            這則訊息是從哪裡收到的？
          </h1>

          <p className="mt-6 text-[18px] leading-8 text-[#5b6472] font-normal">
            這有助於我們比對正確平台的官方資訊
          </p>
        </div>

        {/* options */}
        <div className="mt-10 space-y-4">
          <button
            type="button"
            onClick={() => navigate('/message/input')}
            className="flex w-full items-center gap-4 rounded-[12px] border border-[#dedede] bg-white px-6 py-8 text-left transition-all duration-200 hover:shadow-md"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              height="30"
              viewBox="0 -960 960 960"
              width="30"
              fill="#264653"
              className="shrink-0"
            >
              <path d="M348.5-531.5Q360-543 360-560t-11.5-28.5Q337-600 320-600t-28.5 11.5Q280-577 280-560t11.5 28.5Q303-520 320-520t28.5-11.5Zm160 0Q520-543 520-560t-11.5-28.5Q497-600 480-600t-28.5 11.5Q440-577 440-560t11.5 28.5Q463-520 480-520t28.5-11.5Zm160 0Q680-543 680-560t-11.5-28.5Q657-600 640-600t-28.5 11.5Q600-577 600-560t11.5 28.5Q623-520 640-520t28.5-11.5ZM80-80v-720q0-33 23.5-56.5T160-880h640q33 0 56.5 23.5T880-800v480q0 33-23.5 56.5T800-240H240L80-80Zm126-240h594v-480H160v525l46-45Zm-46 0v-480 480Z" />
            </svg>
            <span className="text-[18px] font-medium text-[#444b57]">
              手機簡訊
            </span>
          </button>

        </div>
      </div>
    </div>
  );
}

export default MessageSourcePage;