import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { checkNumber } from '../../features/number-check/api';
import { mapNumberCheckResult } from '../../features/number-check/mapper';
import ProgressHeader from '../../components/common/ProgressHeader';

function NumberInputPage() {
  const navigate = useNavigate();
  const [phoneNumber, setPhoneNumber] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const handleCheck = async () => {
    try {
      setIsLoading(true);

      const apiResult = await checkNumber('TW', phoneNumber);
      const mappedResult = mapNumberCheckResult(phoneNumber, apiResult);

      console.log('number api result:', apiResult);
      console.log('number mapped result:', mappedResult);

      navigate('/number/result', {
        state: mappedResult,
      });
    } catch (error) {
      console.error('Number check failed:', error);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex justify-center bg-[#f3f4f6]">
      <div className="flex min-h-screen w-full max-w-[420px] flex-col bg-[#f3f4f6] px-6 pt-8 pb-6">
        {/* top bar */}
        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={() => navigate('/number/source')}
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
            對方的來電號碼是什麼？
          </h1>

          <p className="mt-6 text-[18px] leading-8 font-normal text-[#5b6472]">
            請輸入完整號碼，包含國碼（如有）
            <br />
            例如：+886123456789
          </p>
        </div>

        {/* input */}
        <div className="mt-10">
          <input
            type="tel"
            placeholder="+886123456789"
            value={phoneNumber}
            onChange={(e) => setPhoneNumber(e.target.value)}
            className="h-[64px] w-full rounded-[999px] border-2 border-[#c9ced6] bg-transparent px-5 text-[18px] text-[#444b57] placeholder:text-[#9ca3af] focus:outline-none "
          />
        </div>

        {/* check button */}
        <div className="mt-auto pt-10">
          <button
            type="button"
            onClick={handleCheck}
            disabled={
              isLoading || 
              !phoneNumber.trim() ||
              !phoneNumber.startsWith('+') ||
              !((phoneNumber.length) == 13) 
            }
            className="w-full rounded-[999px] bg-[#2a9d8f] py-5 text-center text-[18px] font-medium text-white transition-all duration-200 hover:bg-[#264653] hover:shadow-xl disabled:opacity-60"
          >
            {isLoading ? '檢測中...' : '檢測'}
          </button>
        </div>
      </div>
    </div>
  );
}

export default NumberInputPage;