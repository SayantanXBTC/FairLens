import { useState, useEffect } from 'react'
import { getDomainConfigs, getDomainConfig } from '../services/api.js'

// Module-level cache — shared across all hook instances
const cache = { all: null, byDomain: {} }

/**
 * Fetch config for a single domain (or both if domain is undefined).
 * Returns { config, loading, error }.
 */
export function useDomainConfig(domain) {
  const [config, setConfig]   = useState(domain ? cache.byDomain[domain] ?? null : cache.all)
  const [loading, setLoading] = useState(!config)
  const [error, setError]     = useState(null)

  useEffect(() => {
    if (config) return  // already cached

    let cancelled = false

    async function fetch() {
      try {
        const result = domain
          ? await getDomainConfig(domain)
          : await getDomainConfigs()

        if (cancelled) return

        if (domain) {
          cache.byDomain[domain] = result
        } else {
          cache.all = result
          // also populate per-domain cache from the combined response
          Object.entries(result).forEach(([k, v]) => { cache.byDomain[k] = v })
        }

        setConfig(result)
      } catch (err) {
        if (!cancelled) setError(err)
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    fetch()
    return () => { cancelled = true }
  }, [domain]) // eslint-disable-line react-hooks/exhaustive-deps

  return { config, loading, error }
}

/** Convenience: fetch both domains and return { job, loan, loading, error } */
export function useAllDomainConfigs() {
  const { config, loading, error } = useDomainConfig(undefined)
  return {
    job:   config?.job   ?? null,
    loan:  config?.loan  ?? null,
    loading,
    error,
  }
}
