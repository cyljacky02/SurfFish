import { createContext, useContext, useState } from 'react';
import type { MessageResultViewModel } from '../features/content-check/types';

type FlowContextType = {
  messageImage: File | null;
  setMessageImage: React.Dispatch<React.SetStateAction<File | null>>;
  messageImagePreviewUrl: string | null;
  setMessageImagePreviewUrl: React.Dispatch<React.SetStateAction<string | null>>;
  messageResult: MessageResultViewModel | null;
  setMessageResult: React.Dispatch<React.SetStateAction<MessageResultViewModel | null>>;
};

const FlowContext = createContext<FlowContextType | null>(null);

export function FlowProvider({ children }: { children: React.ReactNode }) {
  const [messageImage, setMessageImage] = useState<File | null>(null);
  const [messageImagePreviewUrl, setMessageImagePreviewUrl] = useState<string | null>(null);
  const [messageResult, setMessageResult] = useState<MessageResultViewModel | null>(null);

  return (
    <FlowContext.Provider
      value={{
        messageImage,
        setMessageImage,
        messageImagePreviewUrl,
        setMessageImagePreviewUrl,
        messageResult,
        setMessageResult,
      }}
    >
      {children}
    </FlowContext.Provider>
  );
}

export function useFlowContext() {
  const context = useContext(FlowContext);

  if (!context) {
    throw new Error('useFlowContext must be used within FlowProvider');
  }

  return context;
}