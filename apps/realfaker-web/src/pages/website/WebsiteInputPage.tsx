import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { checkUrlWithFallback } from '../../features/url-check/api';
import { mapUrlCheckResult } from '../../features/url-check/mapper';
import ProgressHeader from '../../components/common/ProgressHeader';

function WebsiteInputPage() {
  const navigate = useNavigate();
  const [url, setUrl] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const handleCheck = async () => {
    try {
      setIsLoading(true);

      const apiResult = await checkUrlWithFallback(url);
      const mappedResult = mapUrlCheckResult(url, apiResult);

      console.log('apiResult:', apiResult);
      console.log('mappedResult:', mappedResult);

      navigate('/website/result', {
        state: mappedResult,
      });
    } catch (error) {
      console.error('Website check failed:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const isValidWebsiteInput = (value: string) => {
    const trimmed = value.trim();

    if (!trimmed) return false;
    if (/\s/.test(trimmed)) return false;

    const hasValidPrefix =
      trimmed.startsWith('http://') ||
      trimmed.startsWith('https://') ||
      trimmed.startsWith('www.');

    if (!hasValidPrefix) return false;

    const normalized = trimmed.startsWith('www.')
      ? `https://${trimmed}`
      : trimmed;

    try {
      const parsed = new URL(normalized);
      return !!parsed.hostname && parsed.hostname.includes('.');
    } catch {
      return false;
    }
  };

  const isUrlValid = isValidWebsiteInput(url);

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

          <ProgressHeader progress={75} />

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
            請輸入要查詢的連結
          </h1>

          <p className="mt-6 text-[18px] leading-8 font-normal text-[#5b6472]">
            請在下方輸入網址，例如：
            <br />
            <strong>https://www.post.gov.tw</strong>
          </p>
        </div>

        {/* input */}
        <div className="mt-6">
          <input
            type="url"
            placeholder="http://malicious-web.com"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            className="h-[64px] w-full rounded-[999px] border-2 border-[#c9ced6] bg-transparent px-5 text-[18px] text-[#444b57] placeholder:text-[#9ca3af] focus:outline-none"
          />
        </div>

        {/* info box */}
        <div className="mt-6 rounded-[8px] bg-[#eef2f6] px-6 py-6">
          <div className="flex items-start gap-4">
            <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#2a9d8f] text-white text-[18px] font-bold">
              !
            </div>

            <p className="text-[16px] leading-6 text-[#444b57]">
              appName 能夠偵測惡意連結，但目前僅能確認政府、銀行與醫院的官方連結為安全。
            </p>
          </div>
        </div>

        {/* check button */}
        <div className="mt-auto pt-10">
          <button
            type="button"
            onClick={handleCheck}
            disabled={isLoading || !isUrlValid}
            className="w-full rounded-[999px] bg-[#2a9d8f] py-5 text-center text-[18px] font-medium text-white transition-all duration-200 hover:bg-[#264653] hover:shadow-xl disabled:opacity-60"
          >
            {isLoading ? '檢測中...' : '檢測'}
          </button>
        </div>
      </div>
    </div>
  );
}

export default WebsiteInputPage;