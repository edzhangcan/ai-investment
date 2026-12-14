let cachedDict: Record<string, any> | null = null;
let inflightPromise: Promise<Record<string, any>> | null = null;

export function getCachedJargonDictionary(): Record<string, any> | null {
  return cachedDict;
}

export async function loadJargonDictionary(): Promise<Record<string, any>> {
  if (cachedDict) return cachedDict;
  if (!inflightPromise) {
    inflightPromise = import('../../data/jargon_dictionary.json')
      .then((mod) => {
        cachedDict = ((mod as any).default || mod) as Record<string, any>;
        return cachedDict;
      })
      .catch((err) => {
        inflightPromise = null;
        throw err;
      });
  }
  return inflightPromise;
}
