import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Link, useParams } from 'react-router-dom';
import axios from 'axios';
import Neo4jStyleGraph from './Componenets/Neo4jStyleGraph';
const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

function App() {
  return (
    <Router>
      <div className="container">
        <div className="header">
          <h1>Image Metadata Explorer</h1>
          <nav className="nav">
            <Link to="/">Home</Link>
            <Link to="/images">Images</Link>
            <Link to="/categories">Categories</Link>
            <Link to="/graph">Graph View</Link>
          </nav>
        </div>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/images" element={<ImageList />} />
          <Route path="/images/:id" element={<ImageDetail />} />
          <Route path="/categories" element={<CategoryList />} />
          <Route path="/graph" element={<Neo4jStyleGraph />} />
        </Routes>
      </div>
    </Router>
  );
}

function Home() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchStats();
  }, []);

  const fetchStats = async () => {
    try {
      const response = await axios.get(`${API_URL}/api/stats`);
      console.log(response)
      setStats(response.data);
      setLoading(false);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  if (loading) return <div className="loading">Loading statistics...</div>;
  if (error) return <div className="error">Error: {error}</div>;

  return (
    <div>
      <h2>Overview</h2>
      <div className="stats">
        <div className="stat-card">
          <h3>Total Images</h3>
          <div className="value">{stats.total_images}</div>
        </div>
        <div className="stat-card">
          <h3>OCR Completed</h3>
          <div className="value">{stats.ocr_completed}</div>
        </div>
        <div className="stat-card">
          <h3>LLM Processed</h3>
          <div className="value">{stats.llm_completed}</div>
        </div>
        <div className="stat-card">
          <h3>Categories</h3>
          <div className="value">{stats.categories_count}</div>
        </div>
        <div className="stat-card">
          <h3>Tags</h3>
          <div className="value">{stats.tags_count}</div>
        </div>
      </div>
    </div>
  );
}

function ImageList() {
  const [images, setImages] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [category, setCategory] = useState('');
  const [tag, setTag] = useState('');
  const [search, setSearch] = useState('');
  const [categories, setCategories] = useState([]);
  const [tags, setTags] = useState([]);

  useEffect(() => {
    fetchCategories();
    fetchTags();
    fetchImages();
  }, [category, tag, search]);

  const fetchCategories = async () => {
    try {
      const response = await axios.get(`${API_URL}/api/categories`);
      setCategories(response.data.categories);
    } catch (err) {
      console.error('Error fetching categories:', err);
    }
  };

  const fetchTags = async () => {
    try {
      const response = await axios.get(`${API_URL}/api/tags`);
      setTags(response.data.tags);
    } catch (err) {
      console.error('Error fetching tags:', err);
    }
  };

  const fetchImages = async () => {
    try {
      setLoading(true);
      const params = {};
      if (category) params.category = category;
      if (tag) params.tag = tag;
      if (search) params.search = search;
      
      const response = await axios.get(`${API_URL}/api/images`, { params });
      setImages(response.data);
      console.log(response.data);
      setLoading(false);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  if (loading) return <div className="loading">Loading images...</div>;
  if (error) return <div className="error">Error: {error}</div>;

  return (
    <div>
      <h2>Images</h2>
      <div className="filter-bar">
        <input
          type="text"
          placeholder="Search..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <select value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All Categories</option>
          {categories.map((cat) => (
            <option key={cat} value={cat}>{cat}</option>
          ))}
        </select>
        <select value={tag} onChange={(e) => setTag(e.target.value)}>
          <option value="">All Tags</option>
          {tags.map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
      </div>
      <div className="image-grid">
        {images.map((img) => (
          <ImageCard key={img.image_id} image={img} />
        ))}
      </div>
    </div>
  );
}

function ImageCard({ image }) {
  return (
    <div className="image-card">
      <a href={`/images/${image.image_id}`}>
        <img 
          src={`${API_URL}/api/images/${image.image_id}/file`}
          alt={image.file_name}
        />
        <div className="image-card-content">
          <h3>{image.file_name}</h3>
          {image.category && (
            <div className="category">{image.category}</div>
          )}
          {image.tags && image.tags.length > 0 && (
            <div className="tags">
              {image.tags.map((tag, idx) => (
                <span key={idx} className="tag">{tag}</span>
              ))}
            </div>
          )}
        </div>
      </a>
    </div>
  );
}

function ImageDetail() {
  const { id } = useParams();
  const [image, setImage] = useState(null);
  const [ocr, setOcr] = useState(null);
  const [relationships, setRelationships] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchImageDetails();
  }, [id]);

  const fetchImageDetails = async () => {
    try {
      setLoading(true);
      const [imageRes, ocrRes, relRes] = await Promise.all([
        axios.get(`${API_URL}/api/images/${id}`),
        axios.get(`${API_URL}/api/images/${id}/ocr`).catch(() => null),
        axios.get(`${API_URL}/api/images/${id}/relationships`).catch(() => null)
      ]);
      
      setImage(imageRes.data);
      setOcr(ocrRes?.data || null);
      setRelationships(relRes?.data || []);
      console.log('test', imageRes.data);
      console.log('ocr', ocrRes?.data);
      console.log('ocr', relRes?.data);
      setLoading(false);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  if (loading) return <div className="loading">Loading image details...</div>;
  if (error) return <div className="error">Error: {error}</div>;
  if (!image) return <div className="error">Image not found</div>;

  return (
    <div className="image-detail">
      <div className="image-detail-header">
        <img 
          src={`${API_URL}/api/images/${image.image_id}/file`}
          alt={image.file_name}
        />
        <div className="image-detail-info">
          <h2>{image.file_name}</h2>
          {image.category && (
            <div className="category">{image.category}</div>
          )}
          {image.tags && image.tags.length > 0 && (
            <div className="tags">
              {image.tags.map((tag, idx) => (
                <span key={idx} className="tag">{tag}</span>
              ))}
            </div>
          )}
          <div>
            <strong>OCR Status:</strong> {image.ocr_status || 'Pending'}
          </div>
          <div>
            <strong>LLM Status:</strong> {image.llm_status || 'Pending'}
          </div>
        </div>
      </div>
      
      {ocr && ocr.raw_text && (
        <div className="ocr-text">
          <h3>Extracted Text:</h3>
          <p>{ocr.raw_text}</p>
          {ocr.ocr_quality_score && (
            <p><strong>Quality Score:</strong> {ocr.ocr_quality_score.toFixed(2)}</p>
          )}
        </div>
      )}
      
      {relationships.length > 0 && (
        <div>
          <h3>Related Images:</h3>
          <div className="image-grid">
            {relationships.map((rel) => (
              <div key={rel.target_id} className="image-card">
                <a href={`/images/${rel.target_id}`}>
                  <img 
                    src={`${API_URL}/api/images/${rel.target_id}/file`}
                    alt={rel.target_file_name}
                  />
                  <div className="image-card-content">
                    <h3>{rel.target_file_name}</h3>
                    {rel.target_category && (
                      <div className="category">{rel.target_category}</div>
                    )}
                  </div>
                </a>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function CategoryList() {
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchCategories();
  }, []);

  const fetchCategories = async () => {
    try {
      const response = await axios.get(`${API_URL}/api/categories`);
      setCategories(response.data.categories);
      setLoading(false);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  if (loading) return <div className="loading">Loading categories...</div>;
  if (error) return <div className="error">Error: {error}</div>;

  return (
    <div>
      <h2>Categories</h2>
      <div className="image-grid">
        {categories.map((cat) => (
          <CategoryCard key={cat} category={cat} />
        ))}
      </div>
    </div>
  );
}

function CategoryCard({ category }) {
  return (
    <div className="image-card">
      <a href={`/images?category=${encodeURIComponent(category)}`}>
        <div className="image-card-content">
          <h3>{category}</h3>
          <div className="category">{category}</div>
        </div>
      </a>
    </div>
  );
}

function GraphView() {
  const [graphData, setGraphData] = useState({ nodes: [], edges: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchGraph();
  }, []);

  const fetchGraph = async () => {
    try {
      const response = await axios.get(`${API_URL}/api/graph`);
      setGraphData(response.data);
      setLoading(false);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  if (loading) return <div className="loading">Loading graph...</div>;
  if (error) return <div className="error">Error: {error}</div>;

  // Simple graph visualization using HTML/CSS
  // For production, consider using vis-network or cytoscape.js
  return (
    <div>
      <h2>Relationship Graph</h2>
      <div className="graph-container">
        <p>Graph visualization with {graphData.nodes.length} nodes and {graphData.edges.length} edges.</p>
        <p>For full interactive graph visualization, consider integrating vis-network or cytoscape.js library.</p>
        <div style={{ marginTop: '20px' }}>
          <h3>Nodes:</h3>
          <ul>
            {graphData.nodes.slice(0, 20).map((node) => (
              <li key={node.id}>{node.label} ({node.type})</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

export default App;

