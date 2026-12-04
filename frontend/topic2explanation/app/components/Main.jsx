// main.jsx
"use client";
import React from "react";
import { useState, useEffect } from "react";
import Box1 from "./box1";
import Box2 from "./box2";
import VideoHistory from "./VideoHistory";
import { generateOutput } from "./generateoutput";
import { DEMO_TOPICS } from "../utils/demoTopics";

export default function Main() {
  const [params, setParams] = useState({
    topic: "",
    level: "beginner",
    age: 18,
    creative: 8,
    humour: 6,
    characterName: "Benjamin",
    enableSubtitles: false,
  });
  const [loading, setLoading] = useState(false);
  const [videoUrl, setVideoUrl] = useState("");

  const updateParam = (key, value) => {
    setParams((prev) => ({ ...prev, [key]: value }));
  };

  const handleGenerate = async (topicOverride) => {
    const topicToRun = (topicOverride !== undefined ? topicOverride : params.topic).trim();
    if (!topicToRun || loading) return;

    if (topicOverride !== undefined) {
      updateParam("topic", topicOverride);
    }

    setLoading(true);
    try {
      await generateOutput(
        topicToRun,
        params.level,
        params.age,
        params.creative,
        params.humour,
        params.characterName,
        setLoading,
        setVideoUrl,
        params.enableSubtitles
      );
    } catch (error) {
      console.error("Error in generateOutput:", error);
      setLoading(false);
    }
  };

  // Show info tooltip on page load
  useEffect(() => {
    const timer = setTimeout(() => {
      const infoIcon = document.querySelector('.studio-main-backend-status-icon');
      if (infoIcon) {
        infoIcon.setAttribute('data-show-tooltip', 'true');
        setTimeout(() => {
          infoIcon.removeAttribute('data-show-tooltip');
        }, 8000);
      }
    }, 500);
    return () => clearTimeout(timer);
  }, []);

  const handleHistorySelect = (url) => {
    setVideoUrl(url);
  };

  const handleQuickDemo = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!DEMO_TOPICS || DEMO_TOPICS.length === 0) return;
    const randomTopic = DEMO_TOPICS[Math.floor(Math.random() * DEMO_TOPICS.length)];
    if (randomTopic && randomTopic.trim()) {
      handleGenerate(randomTopic);
    }
  };

  return (
    <div className="space-y-6">
      <div className="studio-layout">
        <div className="studio-main">
          <div className="studio-input-header">
            <Box1
              message={params.topic}
              setMessage={(val) => updateParam("topic", val)}
              loading={loading}
              setLoading={setLoading}
              onGenerate={handleGenerate}
              videoUrl={videoUrl}
            />
            <div className="studio-main-backend-status-icon" title="Backend service is currently offline (requires higher system specs). Only demo videos available." data-tooltip-hint="true">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <circle cx="12" cy="12" r="10" />
                <path d="M12 16v-4" />
                <path d="M12 8h.01" />
              </svg>
              <span className="studio-main-backend-tooltip">
                <div className="studio-tooltip-content">
                  <p>Backend service is currently offline (requires higher system specs) So New Generation won&apos;t be working. Only demo Generated videos available.</p>
                  <button type="button" className="studio-quick-demo-btn" onClick={handleQuickDemo}>
                    🎲 Quick Demo
                  </button>
                </div>
              </span>
            </div>
          </div>
          <VideoHistory
            currentVideoUrl={videoUrl}
            currentTopic={params.topic}
            onSelect={handleHistorySelect}
          />
        </div>
        <aside className="studio-sidebar">
          <Box2
            level={params.level}
            setLevel={(v) => updateParam("level", v)}
            age={params.age}
            setAge={(v) => updateParam("age", v)}
            creative={params.creative}
            setCreative={(v) => updateParam("creative", v)}
            humour={params.humour}
            setHumour={(v) => updateParam("humour", v)}
            characterName={params.characterName}
            setCharacterName={(v) => updateParam("characterName", v)}
            enableSubtitles={params.enableSubtitles}
            setEnableSubtitles={(v) => updateParam("enableSubtitles", v)}
          />
        </aside>
      </div>
    </div>
  );
}
