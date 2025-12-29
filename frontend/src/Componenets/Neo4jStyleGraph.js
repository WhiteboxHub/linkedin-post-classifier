import React, { useState, useEffect, useRef } from "react";
import axios from "axios";
import { Network } from "vis-network";

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

const base_loc = './app/images'
function Neo4jStyleGraph() {
  const [graphData, setGraphData] = useState({ nodes: [], edges: [] });
  const [loading, setLoading] = useState(true);
  const [selectedPost, setSelectedPost] = useState(null);

  const [error, setError] = useState(null);

  const containerRef = useRef(null);
  const networkRef = useRef(null);

  useEffect(() => {
    fetchGraph();
  }, []);

  const fetchGraph = async () => {
    try {
      const res = await axios.get(`${API_URL}/api/graph`);
      setGraphData(res.data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };
  const [filters, setFilters] = useState({
    Post: true,
    Category: true,
    Tag: true
  });
  

  // Build Neo4j-style graph whenever data changes
  useEffect(() => {
    if (!containerRef.current || !graphData.nodes.length) return;
    let filteredNodes = graphData.nodes;
  let filteredEdges = graphData.edges;

  // --- If a post is selected, show only its neighborhood ---
  if (selectedPost) {
    const selectedId = String(selectedPost);

    // edges connected to the post
    filteredEdges = graphData.edges.filter(
      e =>
        String(e.source) === selectedId ||
        String(e.target) === selectedId
    );

    // nodes connected to those edges (including the post itself)
    const visibleIds = new Set(
      [
        selectedId,
        ...filteredEdges.map(e => String(e.source)),
        ...filteredEdges.map(e => String(e.target))
      ]
    );

    filteredNodes = graphData.nodes.filter(n =>
      visibleIds.has(String(n.id))
    );
  }

  const nodes = filteredNodes.map(n => ({
    id: String(n.id),
    label: n.label,
    group: n.type,
    shape: "dot",
    size: 22,
    font: { size: 14, color: "#ffffff" },
    borderWidth: 2
  }));

  const edges = filteredEdges.map(e => ({
    from: String(e.source),
    to: String(e.target),
    arrows: "to",
    label: e.type || "",
    font: { align: "middle", size: 12 },
    color: { color: "#9cc4ff", opacity: 0.9 },
    smooth: { type: "cubicBezier" }
  }));
    // const nodes = graphData.nodes.map(n => ({
    //   id: n.id,
    //   label: n.label,
    //   group: n.type,   // <-- use node label as group
    //   shape: "dot",
    //   size: 22,
    //   font: { size: 14, color: "#ffffff" },
    //   borderWidth: 2
    // }));

    // const edges = graphData.edges.map(e => ({
    //   from: e.source,
    //   to: e.target,
    //   arrows: "to",
    //   label: e.type || "",   // <-- use relationship type
    //   font: { align: "middle", size: 12 },
    //   color: { color: "#9cc4ff", opacity: 0.9 },
    //   smooth: { type: "cubicBezier" }
    // }));

    const options = {
      physics: {
        stabilization: false,
        barnesHut: { gravity: -20000, springLength: 120 }
      },
      nodes: {
        color: {
          background: "#2a7fff",
          border: "#ffffff",
          highlight: { background: "#ffba00", border: "#ffffff" }
        }
      },
      groups: {
        Post:     { color: { background: "#6A9CFD" } },
        Tag:      { color: { background: "#59C3C3" } },
        Category: { color: { background: "#F47373" } }
      },
      edges: {
        width: 2,
        smooth: true
      },
      interaction: {
        hover: true,
        dragNodes: true,
        zoomView: true,
        selectConnectedEdges: true
      }
    };

    networkRef.current?.destroy();
    networkRef.current = new Network(
      containerRef.current,
      { nodes, edges },
      options
    );

    return () => networkRef.current?.destroy();
  }, [graphData, selectedPost]);

  if (loading) return <div className="loading">Loading graph...</div>;
  if (error) return <div className="error">Error: {error}</div>;

  return (

    <div>
        <div style={{ marginBottom: 12 }}>
  <select
    value={selectedPost || ""}
    onChange={(e) => setSelectedPost(e.target.value || null)}
  >
    <option value="">Show full graph</option>

    {graphData.nodes
      .filter(n => n.type === "Post")
      .map(post => (
        <option key={post.id} value={post.id}>
          {post.label || post.id}
        </option>
      ))}
  </select>
</div>

    
      <h2>Relationship Graph</h2>

      <div style={{ marginBottom: 12, opacity: 0.8 }}>
        {graphData.nodes.length} nodes • {graphData.edges.length} relationships
      </div>

      <div
        ref={containerRef}
        style={{
          width: "100%",
          height: "650px",
          background: "radial-gradient(#0f172a, #020617)",
          borderRadius: "8px"
        }}
      />
    </div>
  );
}

export default Neo4jStyleGraph;
