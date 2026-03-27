import type {
  ContentCheckApiPollResponse,
  ContentCheckApiStartResponse,
} from './types';

const API_BASE = import.meta.env.VITE_API_BASE_URL;
const API_KEY = import.meta.env.VITE_API_KEY;

function sleep(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export function fileToDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();

    reader.onload = () => {
      if (typeof reader.result === 'string') {
        resolve(reader.result);
      } else {
        reject(new Error('Failed to convert file to base64'));
      }
    };

    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

export async function startContentCheck(
  region: string,
  image: string,
  language = 'zh-TW'
): Promise<ContentCheckApiStartResponse> {
  const response = await fetch(`${API_BASE}/content-check`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'x-api-key': API_KEY,
      'Accept-Language': language,
    },
    body: JSON.stringify({
      region,
      image,
    }),
  });

  const data = await response.json();

  if (!response.ok) {
    throw {
      status: response.status,
      data,
    };
  }

  return data;
}

export async function getContentCheckResult(
  jobId: number,
  language = 'zh-TW'
): Promise<{ statusCode: number; data: ContentCheckApiPollResponse | any }> {
  const response = await fetch(`${API_BASE}/content-check/${jobId}`, {
    method: 'GET',
    headers: {
      'x-api-key': API_KEY,
      'Accept-Language': language,
    },
  });

  const data = await response.json();

  return {
    statusCode: response.status,
    data,
  };
}

export async function runContentCheckWithPolling(
  file: File,
  region = 'TW',
  language = 'zh-TW'
): Promise<ContentCheckApiPollResponse> {
  const image = await fileToDataUrl(file);
  const startResult = await startContentCheck(region, image, language);
  const jobId = startResult.job_id;

  const maxAttempts = 12;

  for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
    const pollResult = await getContentCheckResult(jobId, language);

    if (pollResult.statusCode === 429) {
      await sleep(3500);
      continue;
    }

    if (pollResult.statusCode !== 200) {
      throw {
        status: pollResult.statusCode,
        data: pollResult.data,
      };
    }

    const result = pollResult.data;

    if (result.status === 3) {
      return result;
    }

    if (result.status === 2) {
      throw {
        status: 200,
        data: result,
      };
    }

    await sleep(3000);
  }

  throw new Error('Polling timeout');
}