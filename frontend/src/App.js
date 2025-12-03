import React, { useState } from 'react';
import { BrowserRouter as Router, Routes, Route, Link } from 'react-router-dom';
import './App.css';
import AutomationPage from './pages/AutomationPage';
import TransactionList from './pages/TransactionList';

function App() {
  return (
    <Router>
      <div className="App">
        <header className="App-header">
          <nav className="navbar">
            <div className="nav-container">
              <h1 className="nav-title">Belgian Tax Form Automation</h1>
              <div className="nav-links">
                <Link to="/" className="nav-link">Transactions</Link>
                <Link to="/automation" className="nav-link">Automation</Link>
              </div>
            </div>
          </nav>
        </header>

        <main className="main-content">
          <Routes>
            <Route path="/" element={<TransactionList />} />
            <Route path="/automation" element={<AutomationPage />} />
          </Routes>
        </main>

        <footer className="App-footer">
          <p>Secure localhost-only tax form automation • All data stays on your machine</p>
        </footer>
      </div>
    </Router>
  );
}

export default App;