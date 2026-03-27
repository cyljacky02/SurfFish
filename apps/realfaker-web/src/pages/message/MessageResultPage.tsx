import { useNavigate } from 'react-router-dom';
import { useFlowContext } from '../../context/FlowContext';

function MessageResultPage() {
  const navigate = useNavigate();
  const { messageResult } = useFlowContext();

  if (!messageResult) {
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

  const heroBgClass =
    messageResult.kind === 'danger'
      ? 'bg-[#cf3434]'
      : messageResult.kind === 'safe'
      ? 'bg-[#2563eb]'
      : 'bg-[#6b7280]';

  const icon =
    messageResult.kind === 'danger'
      ? '⚠️'
      : messageResult.kind === 'safe'
      ? '✅'
      : 'ℹ️';

  const cardTitleColor =
    messageResult.kind === 'danger'
      ? 'text-[#cf3434]'
      : messageResult.kind === 'safe'
      ? 'text-[#2563eb]'
      : 'text-[#444b57]';

  return (
    <div className="min-h-screen flex justify-center bg-[#f3f4f6]">
      <div className="w-full max-w-[420px] min-h-screen bg-[#f3f4f6]">
        <div className={`${heroBgClass} px-6 pt-12 pb-20 text-center text-white`}>
          <div className="text-4xl">{icon}</div>

          <h1 className="mt-6 text-[28px] font-bold leading-10">
            {messageResult.heroTitle}
          </h1>

          <p className="mt-6 text-[18px] leading-8">
            {messageResult.heroSubtitle}
          </p>
        </div>

        <div className="-mt-10 px-4">
          <div className="rounded-[24px] bg-white px-6 py-6 shadow-sm">
            <h2 className={`text-[18px] font-semibold ${cardTitleColor}`}>
              {messageResult.cardTitle}
            </h2>

            <p className="mt-4 text-[16px] leading-7 text-[#5b6472]">
              {messageResult.cardDescription}
            </p>

            {messageResult.bullets?.length > 0 && (
              <div className="mt-6 space-y-3">
                {messageResult.bullets.map((item, index) => (
                  <p key={index} className="text-[15px] leading-6 text-[#444b57]">
                    • {item}
                  </p>
                ))}
              </div>
            )}

            {messageResult.reminder && (
              <div className="mt-6 rounded-[12px] bg-[#f8f9fb] px-4 py-4">
                <p className="text-[14px] font-medium text-[#444b57]">Reminder</p>
                <p className="mt-2 text-[15px] leading-6 text-[#5b6472]">
                  {messageResult.reminder}
                </p>
              </div>
            )}
          </div>
        </div>

        <div className="px-6 pt-16 pb-10">
          <button
            type="button"
            onClick={() => navigate('/message/input')}
            className="w-full rounded-[999px] bg-[#2563eb] py-5 text-center text-[18px] font-medium text-white"
          >
            了解
          </button>
        </div>
      </div>
    </div>
  );
}

export default MessageResultPage;