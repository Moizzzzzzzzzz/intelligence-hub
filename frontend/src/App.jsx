import { useState } from 'react';
import { Upload, FileText, BarChart3, Sparkles, CheckCircle, Loader2, Database, Zap } from 'lucide-react';

function App() {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [dragActive, setDragActive] = useState(false);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      setFile(e.dataTransfer.files[0]);
      setResult(null);
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
      setResult(null);
    }
  };

  const handleSubmit = async () => {
    if (!file) return;
    setLoading(true);
    setResult(null);

    const formData = new FormData();
    formData.append('file', file);
    formData.append('title', `Analysis Report - ${file.name}`);

    try {
      const response = await fetch('http://localhost:8000/report', {
        method: 'POST',
        body: formData,
      });
      
      if (!response.ok) throw new Error('Failed to generate report');
      
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `report_${Date.now()}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      
      setResult({ success: true, message: 'Report downloaded successfully!' });
    } catch (error) {
      setResult({ success: false, message: 'Error generating report. Please try again.' });
    }
    
    setLoading(false);
  };

  return (
    <div style={{ minHeight: '100vh', backgroundColor: '#0f172a', color: 'white', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
      {/* Navbar */}
      <nav style={{ borderBottom: '1px solid #1e293b', backgroundColor: 'rgba(15, 23, 42, 0.8)', position: 'sticky', top: 0, zIndex: 50 }}>
        <div style={{ maxWidth: '1200px', margin: '0 auto', padding: '0 24px', height: '64px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <div style={{ width: '40px', height: '40px', background: 'linear-gradient(135deg, #3b82f6, #9333ea)', borderRadius: '12px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <BarChart3 style={{ width: '24px', height: '24px', color: 'white' }} />
            </div>
            <span style={{ fontSize: '20px', fontWeight: 'bold', color: 'white' }}>Intelligence Hub</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '8px 16px', backgroundColor: 'rgba(30, 41, 59, 0.5)', borderRadius: '9999px', border: '1px solid #334155' }}>
            <span style={{ width: '8px', height: '8px', backgroundColor: '#10b981', borderRadius: '50%' }}></span>
            <span style={{ fontSize: '14px', color: '#94a3b8' }}>System Online</span>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <div style={{ position: 'relative', overflow: 'hidden' }}>
        <div style={{ maxWidth: '896px', margin: '0 auto', padding: '64px 24px 48px', textAlign: 'center' }}>
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', padding: '8px 16px', backgroundColor: 'rgba(30, 41, 59, 0.5)', borderRadius: '9999px', border: '1px solid #334155', marginBottom: '24px' }}>
            <Sparkles style={{ width: '16px', height: '16px', color: '#fbbf24' }} />
            <span style={{ fontSize: '14px', color: '#94a3b8' }}>Powered by Groq AI</span>
          </div>
          
          <h1 style={{ fontSize: '48px', fontWeight: 'bold', marginBottom: '24px', lineHeight: 1.1 }}>
            <span style={{ color: 'white' }}>Autonomous Business</span>
            <br />
            <span style={{ background: 'linear-gradient(135deg, #60a5fa, #c084fc)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent' }}>Intelligence</span>
          </h1>
          
          <p style={{ fontSize: '18px', color: '#94a3b8', maxWidth: '600px', margin: '0 auto', lineHeight: 1.6 }}>
            Upload your data. Our AI analyzes trends, generates insights, and creates professional PDF reports automatically.
          </p>
        </div>
      </div>

      {/* Main Content */}
      <div style={{ maxWidth: '672px', margin: '0 auto', padding: '0 24px 80px' }}>
        {/* Upload Card */}
        <div style={{ backgroundColor: '#1e293b', border: '1px solid #334155', borderRadius: '16px', padding: '32px' }}>
          
          {!file ? (
            <div 
              style={{ 
                border: `2px dashed ${dragActive ? '#3b82f6' : '#475569'}`, 
                borderRadius: '12px', 
                padding: '48px', 
                textAlign: 'center',
                backgroundColor: dragActive ? 'rgba(59, 130, 246, 0.1)' : 'rgba(30, 41, 59, 0.5)',
                transition: 'all 0.3s',
                cursor: 'pointer'
              }}
              onDragEnter={handleDrag}
              onDragLeave={handleDrag}
              onDragOver={handleDrag}
              onDrop={handleDrop}
            >
              <input
                type="file"
                onChange={handleFileChange}
                style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', opacity: 0, cursor: 'pointer' }}
                accept=".csv,.pdf,.xlsx,.json"
              />
              
              <div style={{ width: '80px', height: '80px', margin: '0 auto 24px', borderRadius: '16px', background: 'linear-gradient(135deg, #1e293b, #334155)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <Upload style={{ width: '40px', height: '40px', color: '#64748b' }} />
              </div>
              
              <p style={{ fontSize: '20px', fontWeight: '600', color: 'white', marginBottom: '8px' }}>
                Drop your file here
              </p>
              <p style={{ color: '#94a3b8', marginBottom: '24px' }}>
                or click to browse from your computer
              </p>
              
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '12px' }}>
                {['CSV', 'Excel', 'PDF', 'JSON'].map((format) => (
                  <span key={format} style={{ padding: '6px 12px', borderRadius: '9999px', backgroundColor: '#1e293b', border: '1px solid #334155', fontSize: '12px', color: '#64748b' }}>
                    {format}
                  </span>
                ))}
              </div>
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '16px', padding: '16px', borderRadius: '12px', backgroundColor: 'rgba(30, 41, 59, 0.5)', border: '1px solid #334155' }}>
                <div style={{ width: '48px', height: '48px', borderRadius: '12px', backgroundColor: 'rgba(16, 185, 129, 0.2)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                  <FileText style={{ width: '24px', height: '24px', color: '#34d399' }} />
                </div>
                <div style={{ flex: 1 }}>
                  <p style={{ fontWeight: '600', color: 'white' }}>{file.name}</p>
                  <p style={{ fontSize: '14px', color: '#64748b' }}>{(file.size / 1024).toFixed(1)} KB</p>
                </div>
                <button 
                  onClick={() => setFile(null)}
                  style={{ color: '#64748b', background: 'none', border: 'none', cursor: 'pointer' }}
                >
                  Change
                </button>
              </div>

              <button
                onClick={handleSubmit}
                disabled={loading}
                style={{ 
                  width: '100%', 
                  padding: '16px', 
                  borderRadius: '12px', 
                  background: loading ? '#475569' : 'linear-gradient(135deg, #3b82f6, #9333ea)',
                  color: 'white',
                  fontWeight: '600',
                  fontSize: '16px',
                  border: 'none',
                  cursor: loading ? 'not-allowed' : 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '12px'
                }}
              >
                {loading ? (
                  <>
                    <Loader2 style={{ width: '20px', height: '20px', animation: 'spin 1s linear infinite' }} />
                    Processing with AI...
                  </>
                ) : (
                  <>
                    <Sparkles style={{ width: '20px', height: '20px' }} />
                    Generate AI Report
                  </>
                )}
              </button>

              {loading && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '12px', padding: '16px', borderRadius: '12px', backgroundColor: 'rgba(59, 130, 246, 0.1)', border: '1px solid rgba(59, 130, 246, 0.2)' }}>
                  <div style={{ width: '32px', height: '32px', borderRadius: '50%', border: '2px solid #3b82f6', borderTopColor: 'transparent', animation: 'spin 1s linear infinite' }}></div>
                  <div>
                    <p style={{ fontWeight: '500', color: '#60a5fa' }}>Analyzing your data</p>
                    <p style={{ fontSize: '14px', color: '#64748b' }}>Groq AI is generating insights and charts...</p>
                  </div>
                </div>
              )}

              {result && (
                <div style={{ 
                  display: 'flex', 
                  alignItems: 'center', 
                  gap: '12px', 
                  padding: '16px', 
                  borderRadius: '12px', 
                  backgroundColor: result.success ? 'rgba(16, 185, 129, 0.1)' : 'rgba(239, 68, 68, 0.1)',
                  border: `1px solid ${result.success ? 'rgba(16, 185, 129, 0.2)' : 'rgba(239, 68, 68, 0.2)'}`
                }}>
                  <CheckCircle style={{ width: '24px', height: '24px', color: result.success ? '#34d399' : '#f87171' }} />
                  <span style={{ color: result.success ? '#6ee7b7' : '#fca5a5' }}>{result.message}</span>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Features */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '16px', marginTop: '32px' }}>
          <div style={{ padding: '24px', borderRadius: '12px', backgroundColor: 'rgba(30, 41, 59, 0.5)', border: '1px solid #334155' }}>
            <Database style={{ width: '24px', height: '24px', color: '#60a5fa', marginBottom: '12px' }} />
            <p style={{ fontWeight: '600', color: 'white', marginBottom: '4px' }}>Multi-Format</p>
            <p style={{ fontSize: '12px', color: '#64748b' }}>CSV, Excel, PDF, JSON</p>
          </div>
          <div style={{ padding: '24px', borderRadius: '12px', backgroundColor: 'rgba(30, 41, 59, 0.5)', border: '1px solid #334155' }}>
            <Zap style={{ width: '24px', height: '24px', color: '#fbbf24', marginBottom: '12px' }} />
            <p style={{ fontWeight: '600', color: 'white', marginBottom: '4px' }}>Fast Analysis</p>
            <p style={{ fontSize: '12px', color: '#64748b' }}>Groq LLM powered</p>
          </div>
          <div style={{ padding: '24px', borderRadius: '12px', backgroundColor: 'rgba(30, 41, 59, 0.5)', border: '1px solid #334155' }}>
            <BarChart3 style={{ width: '24px', height: '24px', color: '#c084fc', marginBottom: '12px' }} />
            <p style={{ fontWeight: '600', color: 'white', marginBottom: '4px' }}>Auto Charts</p>
            <p style={{ fontSize: '12px', color: '#64748b' }}>PDF reports</p>
          </div>
        </div>
      </div>

      <style>{`
        @keyframes spin {
          from { transform: rotate(0deg); }
          to { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
}

export default App;