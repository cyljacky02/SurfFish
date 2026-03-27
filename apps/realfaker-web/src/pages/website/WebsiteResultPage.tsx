import { useLocation, useNavigate } from 'react-router-dom';

function WebsiteResultPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const result = location.state;

  if (!result) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#f3f4f6]">
        <div className="text-center px-6">
          <p className="text-[18px] font-medium text-[#444b57]">
            No result found.
          </p>
          <button
            type="button"
            onClick={() => navigate('/website/input')}
            className="mt-4 rounded-[999px] bg-[#2563eb] px-6 py-3 text-white"
          >
            Go back
          </button>
        </div>
      </div>
    );
  }

  const heroBgClass =
    result.kind === 'danger'
      ? 'bg-[#e76f51]'
      : result.kind === 'safe'
      ? 'bg-[#2a9d8f]'
      : 'bg-[#415a77]';

  const icon =
    result.kind === 'danger' ? (
      <svg
        xmlns="http://www.w3.org/2000/svg"
        height="64"
        viewBox="0 -960 960 960"
        width="64"
        fill="#ffffff"
        className="mx-auto"
      >
        <path d="M330-120 120-330v-300l210-210h300l210 210v300L630-120H330Zm36-190 114-114 114 114 56-56-114-114 114-114-56-56-114 114-114-114-56 56 114 114-114 114 56 56Zm-2 110h232l164-164v-232L596-760H364L200-596v232l164 164Zm116-280Z" />
      </svg>
    ) : result.kind === 'safe' ? (
      <svg
        xmlns="http://www.w3.org/2000/svg"
        height="64"
        viewBox="0 -960 960 960"
        width="64"
        fill="#ffffff"
        className="mx-auto"
      >
        <path d="M280-40q-33 0-56.5-23.5T200-120v-720q0-33 23.5-56.5T280-920h400q33 0 56.5 23.5T760-840v124q18 7 29 22t11 34v80q0 19-11 34t-29 22v404q0 33-23.5 56.5T680-40H280Zm0-80h400v-720H280v720Zm0 0v-720 720Zm162-240 198-198-56-56-142 142-56-56-56 56 112 112Z" />
      </svg>
    ) : (
      <svg
        xmlns="http://www.w3.org/2000/svg"
        height="64"
        viewBox="0 -960 960 960"
        width="64"
        fill="#ffffff"
        className="mx-auto"
      >
        <path d="M280-40q-33 0-56.5-23.5T200-120v-720q0-33 23.5-56.5T280-920h400q33 0 56.5 23.5T760-840v124q18 7 29 22t11 34v80q0 19-11 34t-29 22v404q0 33-23.5 56.5T680-40H280Zm0-80h400v-720H280v720Zm0 0v-720 720Zm229.5-172.5Q522-305 522-322t-12.5-29.5Q497-364 480-364t-29.5 12.5Q438-339 438-322t12.5 29.5Q463-280 480-280t29.5-12.5ZM450-408h60q0-32 6-44t36-42q18-18 30-39t12-45q0-51-33.5-76.5T480-680q-44 0-73 24.5T366-596l54 22q5-17 19-32.5t41-15.5q27 0 40.5 14t13.5 32q0 17-10 30.5T500-518q-35 30-42.5 47t-7.5 63Z" />
      </svg>
    );

  const cardTitleColor =
    result.kind === 'danger'
      ? 'text-[#cf3434]'
      : result.kind === 'safe'
      ? 'text-[#2563eb]'
      : 'text-[#444b57]';

  return (
    <div className="min-h-screen flex justify-center bg-[#f3f4f6]">
      <div className="w-full max-w-[420px] min-h-screen bg-[#f3f4f6]">
        {/* hero */}
        <div className={`${heroBgClass} px-6 pt-12 pb-20 text-center text-white`}>
          <div>{icon}</div>

          <h1 className="mt-6 text-[28px] font-bold leading-10">
            {result.heroTitle}
          </h1>

          <p className="mt-6 text-[18px] leading-8">
            {result.heroSubtitle}
          </p>
        </div>

        {/* main card */}
        <div className="-mt-10 px-4">
          <div className="rounded-[24px] bg-white px-6 py-6 shadow-sm">
            <h2 className={`text-[18px] font-semibold ${cardTitleColor}`}>
              {result.cardTitle}
            </h2>

            <p className="mt-4 whitespace-pre-line text-[16px] leading-7 text-[#5b6472]">
              {result.cardDescription}
            </p>

            {result.notes?.length > 0 && (
              <div className="mt-6 space-y-3">
                {result.notes.map((note: string, index: number) => (
                  <p key={index} className="text-[16px] leading-6 text-[#444b57]">
                    {note}/100
                  </p>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* buttons */}
        <div className="px-6 pt-16 pb-10">
          <button
            type="button"
            onClick={() => navigate('/website/input')}
            className="w-full rounded-[999px] bg-[#2a9d8f] py-5 text-center text-[18px] font-medium text-white transition-all duration-200 hover:bg-[#264653] hover:shadow-xl"
          >
            了解
          </button>
        </div>
      </div>
    </div>
  );
}

export default WebsiteResultPage;