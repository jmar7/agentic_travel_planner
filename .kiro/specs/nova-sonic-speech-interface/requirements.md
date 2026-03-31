# Requirements Document

## Introduction

This feature adds Amazon Nova Sonic speech-to-speech interaction to the Agentic Travel Planner's React/Next.js frontend. Nova Sonic enables real-time, bidirectional voice conversations with the LangGraph travel planning agent running on Bedrock AgentCore. Users can speak their travel requests naturally and hear spoken responses, while the existing chat UI remains fully functional as a parallel interaction mode. The feature covers browser-side audio capture, Nova Sonic streaming integration, audio playback, visual feedback, and the backend proxy layer needed to relay Nova Sonic streams to/from AgentCore.

---

## Glossary

- **Nova_Sonic**: Amazon Nova Sonic, the AWS Bedrock speech-to-speech model that handles real-time bidirectional audio streaming.
- **Voice_Interface**: The React UI component (`VoiceInterface.tsx`) that manages microphone input, audio output, and visual state for voice interaction.
- **Nova_Sonic_Hook**: The `useNovaSonic.ts` React hook that manages the Nova Sonic WebSocket/streaming session lifecycle.
- **Agent_Hook**: The existing `useAgent.ts` React hook that manages the WebSocket connection to Bedrock AgentCore.
- **Chat_Component**: The existing `Chat.tsx` React component that renders the conversation history and text input.
- **Audio_Proxy**: The Next.js API route (backend) that proxies bidirectional Nova Sonic audio streams between the browser and Bedrock, keeping AWS credentials server-side.
- **Transcript**: The text representation of a spoken utterance, produced by Nova Sonic as part of its response stream.
- **Turn**: A single complete exchange — one user voice input followed by one agent voice response.
- **VAD**: Voice Activity Detection — automatic detection of when the user starts and stops speaking.
- **HITL_Gate**: Human-in-the-loop approval gate rendered by `ApprovalGate.tsx`, requiring explicit user confirmation before the agent books travel.
- **Session**: A continuous Nova Sonic streaming connection covering one or more turns.

---

## Requirements

### Requirement 1: Voice Session Lifecycle

**User Story:** As a traveler, I want to start and stop a voice conversation with the travel planner, so that I can plan trips hands-free without switching to a separate app.

#### Acceptance Criteria

1. THE Voice_Interface SHALL display a microphone button that, when activated, initiates a Nova Sonic Session.
2. WHEN the user activates the microphone button, THE Nova_Sonic_Hook SHALL establish a bidirectional streaming connection to the Audio_Proxy within 2 seconds.
3. WHEN a Session is active, THE Voice_Interface SHALL display a visual indicator distinguishing the active state from the idle state.
4. WHEN the user deactivates the microphone button, THE Nova_Sonic_Hook SHALL gracefully close the Session and release all audio resources.
5. IF the Audio_Proxy connection fails to establish within 5 seconds, THEN THE Voice_Interface SHALL display an error message and return to the idle state.
6. IF the Session is unexpectedly disconnected, THEN THE Nova_Sonic_Hook SHALL attempt one automatic reconnection before surfacing an error to the Voice_Interface.

---

### Requirement 2: Microphone Capture and Voice Activity Detection

**User Story:** As a traveler, I want the app to automatically detect when I'm speaking, so that I don't have to press a button to start and stop each utterance.

#### Acceptance Criteria

1. WHEN a Session is active, THE Voice_Interface SHALL capture audio from the user's default microphone using the browser Web Audio API at 16 kHz, 16-bit PCM.
2. WHEN a Session is active, THE Nova_Sonic_Hook SHALL apply VAD to the captured audio stream and transmit only speech segments to the Audio_Proxy.
3. WHEN VAD detects the user is speaking, THE Voice_Interface SHALL display a speaking indicator.
4. WHEN VAD detects the user has stopped speaking, THE Voice_Interface SHALL transition the speaking indicator to a processing state.
5. IF the browser denies microphone permission, THEN THE Voice_Interface SHALL display a permission error message and prevent Session initiation.
6. IF microphone access is lost during an active Session, THEN THE Nova_Sonic_Hook SHALL close the Session and THE Voice_Interface SHALL display a microphone error message.

---

### Requirement 3: Nova Sonic Audio Proxy (Backend)

**User Story:** As a developer, I want a secure server-side proxy for Nova Sonic streaming, so that AWS credentials are never exposed to the browser.

#### Acceptance Criteria

1. THE Audio_Proxy SHALL expose a WebSocket endpoint at `/api/nova-sonic` that the Nova_Sonic_Hook connects to.
2. WHEN the Audio_Proxy receives an audio chunk from the browser, THE Audio_Proxy SHALL forward it to the Nova Sonic Bedrock endpoint using AWS SDK credentials sourced from the server environment.
3. WHEN the Audio_Proxy receives an audio chunk or Transcript from Nova Sonic, THE Audio_Proxy SHALL forward it to the connected browser client.
4. THE Audio_Proxy SHALL enforce one Nova Sonic Session per browser WebSocket connection.
5. IF the browser WebSocket disconnects, THEN THE Audio_Proxy SHALL terminate the corresponding Nova Sonic Session.
6. IF the Nova Sonic Bedrock endpoint returns an error, THEN THE Audio_Proxy SHALL forward a structured error message to the browser and close the connection.
7. THE Audio_Proxy SHALL not log or persist raw audio data.

---

### Requirement 4: Agent Response Audio Playback

**User Story:** As a traveler, I want to hear the travel planner's responses spoken aloud, so that I can receive information without reading the screen.

#### Acceptance Criteria

1. WHEN the Audio_Proxy streams audio response chunks from Nova Sonic, THE Nova_Sonic_Hook SHALL buffer and play them through the browser's Web Audio API with less than 300 ms of initial playback latency after the first chunk arrives.
2. WHEN audio playback is in progress, THE Voice_Interface SHALL display a speaking/playback indicator.
3. WHEN audio playback completes, THE Voice_Interface SHALL return to the active listening state if the Session is still open.
4. THE Voice_Interface SHALL provide a mute control that stops audio playback without closing the Session.
5. WHILE the agent audio response is playing, THE Nova_Sonic_Hook SHALL suppress microphone transmission to prevent echo feedback.

---

### Requirement 5: Transcript Integration with Chat UI

**User Story:** As a traveler, I want my spoken words and the agent's spoken responses to appear in the chat history, so that I have a readable record of the conversation.

#### Acceptance Criteria

1. WHEN Nova Sonic produces a Transcript for a user utterance, THE Chat_Component SHALL append the Transcript as a user message in the conversation history.
2. WHEN Nova Sonic produces a Transcript for an agent response, THE Chat_Component SHALL append the Transcript as an agent message in the conversation history.
3. THE Chat_Component SHALL visually distinguish voice-originated messages from text-typed messages using an icon or label.
4. WHEN a voice Turn completes, THE Agent_Hook SHALL receive the agent Transcript and process it identically to a text-based agent response, including rendering itinerary cards and map updates.
5. THE Chat_Component SHALL remain fully functional for text input while a voice Session is active.

---

### Requirement 6: Human-in-the-Loop (HITL) Voice Confirmation

**User Story:** As a traveler, I want to confirm or reject bookings by voice, so that I can complete the approval flow without switching to keyboard interaction.

#### Acceptance Criteria

1. WHEN the agent reaches a HITL_Gate during a voice Session, THE Voice_Interface SHALL render the HITL_Gate confirmation UI alongside the audio playback of the approval request.
2. WHEN the user says a confirmation phrase (e.g., "yes", "confirm", "go ahead"), THE Nova_Sonic_Hook SHALL emit a confirmation event to the Agent_Hook to resume the agent graph.
3. WHEN the user says a rejection phrase (e.g., "no", "cancel", "stop"), THE Nova_Sonic_Hook SHALL emit a rejection event to the Agent_Hook to halt the booking.
4. THE Voice_Interface SHALL also retain the visual confirm and reject buttons on the HITL_Gate so the user can respond by click if preferred.
5. IF the Nova Sonic Transcript for a HITL response is ambiguous (neither a clear confirmation nor rejection), THEN THE Voice_Interface SHALL prompt the user to confirm again by voice or by clicking the buttons.

---

### Requirement 7: Visual Feedback and Accessibility

**User Story:** As a traveler, I want clear visual feedback about the voice interface state, so that I always know whether the app is listening, processing, or speaking.

#### Acceptance Criteria

1. THE Voice_Interface SHALL display one of four distinct visual states: idle, listening, processing, and speaking.
2. WHEN transitioning between states, THE Voice_Interface SHALL animate the transition within 150 ms.
3. THE Voice_Interface SHALL provide an audio level visualizer (e.g., waveform or bar animation) that reflects real-time microphone input amplitude while in the listening state.
4. THE Voice_Interface SHALL include ARIA live region announcements for state transitions so screen reader users are informed of the current voice interface state.
5. THE Voice_Interface SHALL meet WCAG 2.1 AA color contrast requirements for all state indicators.
6. WHERE the user's browser does not support the Web Audio API or WebSocket, THE Voice_Interface SHALL display a graceful degradation message and hide the microphone button.

---

### Requirement 8: Session Configuration and System Prompt

**User Story:** As a developer, I want to configure the Nova Sonic session with a travel-specific system prompt and voice settings, so that the voice persona matches the travel planner's character.

#### Acceptance Criteria

1. THE Audio_Proxy SHALL initialize each Nova Sonic Session with a system prompt that establishes the travel planner persona, including instructions to keep responses concise for voice delivery (under 100 words per turn).
2. THE Audio_Proxy SHALL configure Nova Sonic to return both audio and Transcript in each response stream.
3. THE Audio_Proxy SHALL allow the voice model ID and voice ID to be configured via environment variables, with documented defaults.
4. WHEN the Nova_Sonic_Hook establishes a Session, THE Audio_Proxy SHALL pass the current AgentCore session ID so Nova Sonic context is correlated with the agent's memory.
