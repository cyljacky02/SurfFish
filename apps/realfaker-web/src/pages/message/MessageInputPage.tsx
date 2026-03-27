import { useNavigate } from 'react-router-dom';
import { useRef } from 'react';
import { useFlowContext } from '../../context/FlowContext';
import ProgressHeader from '../../components/common/ProgressHeader';

function MessageInputPage() {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const {
    setMessageImage,
    setMessageImagePreviewUrl,
  } = useFlowContext();

  const handlePickImage = () => {
    fileInputRef.current?.click();
  };

  const handleImageChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const previewUrl = URL.createObjectURL(file);

    setMessageImage(file);
    setMessageImagePreviewUrl(previewUrl);

    navigate('/message/preview');
  };

  return (
    <div className="min-h-screen flex justify-center bg-[#f3f4f6]">
      <div className="flex min-h-screen w-full max-w-[420px] flex-col bg-[#f3f4f6] px-6 pt-8 pb-6">
        {/* top bar */}
        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={() => navigate('/message/source')}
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

          <ProgressHeader progress={60} />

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
            訊息內容是什麼？
          </h1>

          <p className="mt-6 text-[18px] leading-8 font-normal text-[#5b6472]">
            請提供訊息截圖
          </p>
        </div>

        {/* upload card */}
        <div className="mt-10">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            className="hidden"
            onChange={handleImageChange}
          />

          <button
            type="button"
            onClick={handlePickImage}
            className="flex w-full items-center gap-4 rounded-[12px] border border-[#dedede] bg-transparent px-6 py-4 text-left transition-all duration-200 hover:shadow-md"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              height="30"
              viewBox="0 -960 960 960"
              width="30"
              fill="#264653"
              className="shrink-0"
            >
              <path d="M200-680v-120q0-33 23.5-56.5T280-880h120v80H280v120h-80Zm80 600q-33 0-56.5-23.5T200-160v-120h80v120h120v80H280Zm400-600v-120H560v-80h120q33 0 56.5 23.5T760-800v120h-80ZM560-80v-80h120v-120h80v120q0 33-23.5 56.5T680-80H560Z" />
            </svg>
            <span className="text-[18px] font-normal text-[#444b57]">
              上傳簡訊截圖
            </span>
          </button>
        </div>

        {/*
        OR
        <div className="mt-10 flex items-center gap-4">
          <div className="h-[1px] flex-1 bg-[#dedede]" />
          <span className="text-[16px] font-semibold text-[#6b7280]">OR</span>
          <div className="h-[1px] flex-1 bg-[#dedede]" />
        </div>
        
        Textarea
        <div className="mt-10">
          <textarea
            placeholder="Paste message text"
            className="h-[160px] w-full resize-none rounded-[24px] border-2 border-[#c9ced6] bg-transparent px-6 py-6 text-[16px] text-[#444b57] placeholder:text-[#9ca3af] focus:outline-none"
          />
        </div>
        */}

        {/* next button */}
        <div className="mt-auto pt-10">
          <button
            type="button"
            onClick={() => console.log('next')}
            className="w-full rounded-[8px] bg-[#2a9d8f] py-5 text-center text-[18px] font-medium text-white transition-all duration-200 hover:bg-[#264653] hover:shadow-xl"
          >
            下一步
          </button>
        </div>
      </div>
    </div>
  );
}

export default MessageInputPage;