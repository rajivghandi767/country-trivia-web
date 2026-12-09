import { useState, useEffect, useRef, useCallback } from "react";
import { API_CACHE_TTL_MS } from "@/constants";
import { ApiResponse } from "@/types";

const apiCache: Record<string, { data: unknown; timestamp: number }> = {};

function isPaginatedResponse<T>(val: unknown): val is { results: T } {
  return (
    typeof val === "object" &&
    val !== null &&
    "results" in val &&
    Array.isArray(val.results)
  );
}

function useApi<T>(
  apiCall: () => Promise<ApiResponse<T>>,
  dependencies: React.DependencyList = [],
  options: { cacheKey?: string; cacheTTL?: number; skip?: boolean } = {},
) {
  const { cacheKey, cacheTTL = API_CACHE_TTL_MS, skip = false } = options;
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(!skip);

  const apiCallRef = useRef(apiCall);
  const isMountedRef = useRef(true);
  const requestIdRef = useRef(0);

  useEffect(() => {
    apiCallRef.current = apiCall;
  }, [apiCall]);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  const fetchData = useCallback(
    async (skipCache = false) => {
      const requestId = ++requestIdRef.current;
      setIsLoading(true);
      setError(null);

      if (cacheKey && !skipCache) {
        const cached = apiCache[cacheKey];
        if (cached && Date.now() - cached.timestamp < cacheTTL) {
          if (isMountedRef.current && requestIdRef.current === requestId) {
            setData(cached.data as T);
            setIsLoading(false);
          }
          return;
        }
      }

      try {
        const result = await apiCallRef.current();
        if (!isMountedRef.current || requestIdRef.current !== requestId) {
          return;
        }

        if (result.error) {
          throw new Error(result.error);
        }

        const payload: unknown = result.data;
        const resolvedData = isPaginatedResponse<T>(payload)
          ? payload.results
          : (result.data as T);
        setData(resolvedData);

        if (cacheKey) {
          apiCache[cacheKey] = {
            data: resolvedData,
            timestamp: Date.now(),
          };
        }
      } catch (err) {
        if (!isMountedRef.current || requestIdRef.current !== requestId) {
          return;
        }
        if (import.meta.env.DEV) {
          console.error("Error in API call:", err);
        }
        setError(
          err instanceof Error ? err.message : "An unknown error occurred",
        );
      } finally {
        if (isMountedRef.current && requestIdRef.current === requestId) {
          setIsLoading(false);
        }
      }
    },
    [cacheKey, cacheTTL],
  );

  useEffect(() => {
    if (skip) {
      requestIdRef.current += 1;
      setIsLoading(false);
      return;
    }

    void fetchData();
    // eslint-disable-next-line react-hooks/exhaustive-deps, @eslint-react/exhaustive-deps
  }, [...dependencies, skip, fetchData]);

  return {
    data,
    error,
    isLoading,
    refetch: (skipCache = true) => fetchData(skipCache),
  };
}

export default useApi;
