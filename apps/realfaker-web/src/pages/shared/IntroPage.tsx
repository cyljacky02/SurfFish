import { useNavigate } from 'react-router-dom';

function IntroPage() {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen flex justify-center bg-[#264653]">
      <div className="relative flex min-h-screen w-full max-w-[420px] flex-col bg-[#264653] px-6 pt-8 pb-6 text-white">
        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => navigate('/')}
            className="text-4xl leading-none text-white/95 transition-opacity duration-200 hover:opacity-80"
          >
            ×
          </button>
        </div>

        <div className="mt-8">
          <h1 className="text-[24px] font-bold leading-10">
            遇到可疑內容了嗎？
            <br />
            檢測是否為詐騙
          </h1>
        </div>

        <div className="mt-10">
          {/* Step 1 */}
          <div>
            <div className="flex items-center gap-4">
              <div className="flex h-[56px] w-[56px] shrink-0 items-center justify-center rounded-full bg-white shadow-sm">
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  height="28"
                  viewBox="0 -960 960 960"
                  width="28"
                  fill="#264653"
                >
                  <path d="M440-320v-326L336-542l-56-58 200-200 200 200-56 58-104-104v326h-80ZM240-160q-33 0-56.5-23.5T160-240v-120h80v120h480v-120h80v120q0 33-23.5 56.5T720-160H240Z" />
                </svg>
              </div>

              <p className="max-w-[250px] text-[18px] leading-6 text-white/95">
                將想查詢的<strong>截圖</strong>、<strong>網頁連結</strong>或<strong>手機號碼</strong>傳給我們
              </p>
            </div>

            <div className="ml-[27px] h-[36px] w-[2px] bg-white/80" />
          </div>

          {/* Step 2 */}
          <div>
            <div className="flex items-center gap-4">
              <div className="flex h-[56px] w-[56px] shrink-0 items-center justify-center rounded-full border-2 border-white bg-[#2a9d8f] shadow-sm">
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  height="28"
                  viewBox="0 -960 960 960"
                  width="28"
                  fill="#ffffff"
                >
                  <path d="M323-160q-11 0-20.5-5.5T288-181l-78-139h58l40 80h92v-40h-68l-40-80H188l-57-100q-2-5-3.5-10t-1.5-10q0-4 5-20l57-100h104l40-80h68v-40h-92l-40 80h-58l78-139q5-10 14.5-15.5T323-800h97q17 0 28.5 11.5T460-760v160h-60l-40 40h100v120h-88l-40-80h-92l-40 40h108l40 80h112v200q0 17-11.5 28.5T420-160h-97Zm217 0q-17 0-28.5-11.5T500-200v-200h112l40-80h108l-40-40h-92l-40 80h-88v-120h100l-40-40h-60v-160q0-17 11.5-28.5T540-800h97q11 0 20.5 5.5T672-779l78 139h-58l-40-80h-92v40h68l40 80h104l57 100q2 5 3.5 10t1.5 10q0 4-5 20l-57 100H668l-40 80h-68v40h92l40-80h58l-78 139q-5 10-14.5 15.5T637-160h-97Z" />
                </svg>
              </div>

              <p className="max-w-[250px] text-[18px] leading-6 text-white/95">
                appName 的 AI 檢測功能會協助判斷是否為詐騙
              </p>
            </div>

            <div className="ml-[27px] h-[36px] w-[2px] bg-white/80" />
          </div>

          {/* Step 3 */}
          <div className="flex items-center gap-4">
            <div className="flex h-[56px] w-[56px] shrink-0 items-center justify-center rounded-full bg-white shadow-sm">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                height="28"
                viewBox="0 -960 960 960"
                width="28"
                fill="#264653"
              >
                <path d="M0-240v-63q0-43 44-70t116-27q13 0 25 .5t23 2.5q-14 21-21 44t-7 48v65H0Zm240 0v-65q0-32 17.5-58.5T307-410q32-20 76.5-30t96.5-10q53 0 97.5 10t76.5 30q32 20 49 46.5t17 58.5v65H240Zm540 0v-65q0-26-6.5-49T754-397q11-2 22.5-2.5t23.5-.5q72 0 116 26.5t44 70.5v63H780Zm-455-80h311q-10-20-55.5-35T480-370q-55 0-100.5 15T325-320ZM160-440q-33 0-56.5-23.5T80-520q0-34 23.5-57t56.5-23q34 0 57 23t23 57q0 33-23 56.5T160-440Zm640 0q-33 0-56.5-23.5T720-520q0-34 23.5-57t56.5-23q34 0 57 23t23 57q0 33-23 56.5T800-440Zm-320-40q-50 0-85-35t-35-85q0-51 35-85.5t85-34.5q51 0 85.5 34.5T600-600q0 50-34.5 85T480-480Zm0-80q17 0 28.5-11.5T520-600q0-17-11.5-28.5T480-640q-17 0-28.5 11.5T440-600q0 17 11.5 28.5T480-560Zm1 240Zm-1-280Z" />
              </svg>
            </div>

            <p className="max-w-[250px] text-[18px] leading-6 text-white/95">
              看看社群中是否也有人回報過這項可疑內容
            </p>
          </div>
        </div>

        <div className="mt-auto pt-10">
          <button
            type="button"
            onClick={() => navigate('/check-type')}
            className="w-full rounded-full bg-[#2a9d8f] py-5 text-center text-[18px] font-medium text-white transition-all duration-200 hover:bg-[#264653] hover:shadow-xl"
          >
            開始檢測
          </button>
        </div>
      </div>
    </div>
  );
}

export default IntroPage;