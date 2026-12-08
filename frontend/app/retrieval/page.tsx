"use client";

import { useState } from "react";

interface RetrievalResult {
  chunk_id: string;
  document_id: string;
  title: string;
  chunk_text: string;
  score: number;
  source_url: string;
}

export default function RetrievalExplorer() {
  const [query, setQuery] = useState("");
  const [method, setMethod] = useState<"dense" | "tfidf" | "both">("dense");
  const [topK, setTopK] = useState(5);
  const [results, setResults] = useState<{
    dense?: RetrievalResult[];
    tfidf?: RetrievalResult[];
  }>({});
  const [loading, setLoading] = useState(false);
  const [latency, setLatency] = useState<number | null>(null);

  const handleSearch = async () => {
    if (!query.trim()) return;
    setLoading(true);
    setResults({});
    setLatency(null);

    const startTime = performance.now();
    try {
      const response = await fetch("/api/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, top_k: topK, method }),
      });
      const data = await response.json();
      setResults(data);
      setLatency(Math.round(performance.now() - startTime));
    } catch (error) {
      console.error("Search failed:", error);
    } finally {
      setLoading(false);
    }
  };

  const renderResults = (methodResults: RetrievalResult[], methodName: string) => {
    if (!methodResults || methodResults.length === 0) {
      return <p className="text-gray-500 text-sm">No results</p>;
    }

    return (
      <div>
        <h3 className="font-medium text-sm mb-2 capitalize">{methodName} Results</h3>
        <div className="space-y-2">
          {methodResults.map((result, idx) => (
            <div key={result.chunk_id} className="bg-gray-50 border rounded p-3">
              <div className="flex justify-between items-start mb-1">
                <span className="text-xs font-medium text-blue-600">
                  [{result.chunk_id}]
                </span>
                <span className="text-xs text-gray-600">
                  Score: {result.score.toFixed(4)}
                </span>
              </div>
              <p className="text-xs text-gray-700 mb-1">{result.title}</p>
              <p className="text-xs text-gray-600 line-clamp-2">{result.chunk_text}</p>
              <a
                href={result.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-xs text-blue-500 hover:underline"
              >
                Source
              </a>
            </div>
          ))}
        </div>
      </div>
    );
  };

  return (
    <div className="p-8">
      <h1 className="text-3xl font-bold mb-6">Retrieval Explorer</h1>

      {/* Phase 5 Enhancement Notice */}
      <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 mb-6">
        <h2 className="text-sm font-semibold text-blue-900 mb-1">Phase 5 Enhancement</h2>
        <p className="text-xs text-blue-800">
          Compare sparse (TF-IDF), dense (FAISS), and hybrid retrieval methods.
          Dense retrieval recommended for production (94% Hit@5, MRR 0.8112).
        </p>
      </div>

      {/* Search Controls */}
      <div className="bg-white border rounded-lg p-4 mb-6">
        <div className="flex gap-4 mb-4">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Enter your question..."
            className="flex-1 px-3 py-2 border rounded-md"
            onKeyPress={(e) => e.key === "Enter" && handleSearch()}
          />
          <select
            value={method}
            onChange={(e) => setMethod(e.target.value as any)}
            className="px-3 py-2 border rounded-md"
          >
            <option value="dense">Dense (FAISS)</option>
            <option value="tfidf">Sparse (TF-IDF)</option>
            <option value="both">Both (Compare)</option>
          </select>
          <select
            value={topK}
            onChange={(e) => setTopK(Number(e.target.value))}
            className="px-3 py-2 border rounded-md"
          >
            <option value={3}>Top 3</option>
            <option value={5}>Top 5</option>
            <option value={10}>Top 10</option>
          </select>
          <button
            onClick={handleSearch}
            disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:bg-gray-400"
          >
            {loading ? "Searching..." : "Search"}
          </button>
        </div>
        {latency !== null && (
          <p className="text-xs text-gray-600">
            Retrieval latency: {latency}ms
          </p>
        )}
      </div>

      {/* Results */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {method === "both" ? (
          <>
            <div>{renderResults(results.dense || [], "Dense (FAISS)")}</div>
            <div>{renderResults(results.tfidf || [], "Sparse (TF-IDF)")}</div>
          </>
        ) : (
          <div className="md:col-span-2">
            {renderResults(
              method === "dense" ? (results.dense || []) : (results.tfidf || []),
              method === "dense" ? "Dense (FAISS)" : "Sparse (TF-IDF)"
            )}
          </div>
        )}
      </div>

      {/* Method Comparison Guide */}
      <div className="mt-8 bg-gray-50 border rounded-lg p-4">
        <h3 className="font-medium mb-2">Retrieval Method Guide</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
          <div>
            <h4 className="font-medium text-green-700">Dense (FAISS) - Recommended</h4>
            <p className="text-gray-600 mt-1">
              Uses sentence transformer embeddings. Higher accuracy (94% Hit@5, MRR 0.8112).
              Latency: ~48ms.
            </p>
          </div>
          <div>
            <h4 className="font-medium text-blue-700">Sparse (TF-IDF)</h4>
            <p className="text-gray-600 mt-1">
              Uses term frequency-inverse document frequency. Lower latency (~1.5ms).
              Accuracy: 90% Hit@5, MRR 0.7489.
            </p>
          </div>
          <div>
            <h4 className="font-medium text-orange-700">Hybrid (RRF)</h4>
            <p className="text-gray-600 mt-1">
              Combines both methods using Reciprocal Rank Fusion. Current implementation
              underperforms (64% Hit@5) and requires tuning.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
