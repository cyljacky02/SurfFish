import { useNavigate } from 'react-router-dom';

function HomePage() {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-[#eef1f5] flex justify-center">
      <div className="w-full max-w-[420px] min-h-screen bg-[#eef1f5]">
        <section className="bg-[#2a9d8f] px-6 pt-20 pb-24 text-white text-center">
          <div className="mb-8 flex justify-center">
            <div className="flex h-36 w-36 items-center justify-center rounded-full bg-white/20">
              <div className="flex h-32 w-32 items-center justify-center rounded-full bg-white/25">
                <div className="flex h-28 w-28 items-center justify-center rounded-full bg-[#dfe7f2]">
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    height="64"
                    viewBox="0 -960 960 960"
                    width="64"
                    fill="#264653"
                  >
                    <path d="M480-40q-186 0-313-69.5T40-280q0-69 64-126.5T280-494v82q-73 23-116.5 59T120-280q0 64 108 112t252 48q144 0 252-48t108-112q0-37-43.5-73T680-412v-82q112 30 176 87.5T920-280q0 101-127 170.5T480-40ZM360-200v-440H160v-80h640v80H600v440h-80v-200h-80v200h-80Zm120-560q-33 0-56.5-23.5T400-840q0-33 23.5-56.5T480-920q33 0 56.5 23.5T560-840q0 33-23.5 56.5T480-760Z" />
                  </svg>
                </div>
              </div>
            </div>
          </div>

          <h1 className="text-[30px] font-extrabold leading-tight">
            檢測工具已就位
          </h1>

          <p className="mx-auto mt-4 max-w-[380px] text-[18px] leading-8 text-white/95 font-normal">
            經標示及確認為詐騙的電話及網站將被封鎖
          </p>
        </section>

        <div className="-mt-14 px-4">
          <div className="rounded-[24px] bg-white px-6 py-5 shadow-sm">
            <div className="flex items-center gap-4 py-4">
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-[#2a9d8f] text-sm text-white">
                ✓
              </div>
              <p className="text-[20px] font-normal text-[#444b57]">
                已啟用<strong>詐騙來電封鎖</strong>
              </p>
            </div>

            <div className="flex items-center gap-4 py-4">
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-[#2a9d8f] text-sm text-white">
                ✓
              </div>
              <p className="text-[20px] font-normal text-[#444b57]">
                已啟用<strong>詐騙網站封鎖</strong>
              </p>
            </div>
          </div>
        </div>

        <div className="space-y-4 px-4 py-6">
          <button
            type="button"
            onClick={() => navigate('/intro')}
            className="w-full rounded-[24px] bg-white px-6 py-6 text-left"
          >

            <div className="flex items-center justify-between gap-4">
                <h2 className="text-[22px] font-semibold text-[#444b57]">
                查詢是否為詐騙
                </h2>

                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  height="24"
                  viewBox="0 -960 960 960"
                  width="24"
                  fill="#4b5563"
                  className="shrink-0"
                >
                  <path d="M647-440H160v-80h487L423-744l57-56 320 320-320 320-57-56 224-224Z" />
                </svg>
            </div>

            <p className="mt-4 max-w-[320px] text-[16px] leading-6 text-[#6b7280]">
                透過可信的來源判斷潛在的詐騙內容
            </p>
          </button>

          <button
            type="button"
            onClick={() => navigate('/')}
            className="w-full rounded-[24px] bg-gray-200 px-6 py-6 text-left"
          >

            <div className="flex items-center justify-between gap-4 disabled">
                <h2 className="text-[22px] font-semibold text-[#444b57]">
                回報詐騙內容
                </h2>

                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  height="24"
                  viewBox="0 -960 960 960"
                  width="24"
                  fill="#4b5563"
                  className="shrink-0"
                >
                  <path d="M647-440H160v-80h487L423-744l57-56 320 320-320 320-57-56 224-224Z" />
                </svg>
            </div>

            <p className="mt-4 max-w-[320px] text-[16px] leading-6 text-[#6b7280]">
                協助我們回報可疑詐騙內容
            </p>
          </button>
        </div>
      </div>
    </div>
  );
}

export default HomePage;