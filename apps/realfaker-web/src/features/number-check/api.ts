const API_BASE = import.meta.env.VITE_API_BASE_URL;
const API_KEY = import.meta.env.VITE_API_KEY;

export async function checkNumber(country: string, number: string) {
  const encodedNumber = encodeURIComponent(number);

  const response = await fetch(
    `${API_BASE}/number-check/${country}/${encodedNumber}`,
    {
      method: 'GET',
      headers: {
        'x-api-key': API_KEY,
      },
    }
  );

  const text = await response.text();

  let data: any;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }

  return {
    status: response.status,
    data,
  };
}