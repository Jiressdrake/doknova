function conversationRoom(conversationId, userId, initialMessages) {
    return {
        userId: userId,
        connected: false,
        reconnecting: false,
        sendError: "",
        draftMessage: "",
        messages: initialMessages || [],
        socket: null,
        reconnectAttempts: 0,
        reconnectTimer: null,
        peerConnection: null,
        localStream: null,

        inCall: false,
        isCallInitiator: false,
        currentRoomToken: null,
        callStatus: "",
        callError: "",
        incomingCall: false,
        incomingCallerName: "",
        incomingRoomToken: null,

        init() {
            this.connectSocket();
            this.$nextTick(() => this.scrollToBottom());
        },

        connectSocket() {
            const protocol = window.location.protocol === "https:" ? "wss" : "ws";
            this.socket = new WebSocket(`${protocol}://${window.location.host}/ws/messaging/${conversationId}/`);

            this.socket.addEventListener("open", () => {
                this.connected = true;
                this.reconnecting = false;
                this.reconnectAttempts = 0;
            });
            this.socket.addEventListener("close", () => {
                this.connected = false;
                this.scheduleReconnect();
            });
            this.socket.addEventListener("error", () => {
                this.connected = false;
            });
            this.socket.addEventListener("message", (event) => this.handleSignal(JSON.parse(event.data)));
        },

        scheduleReconnect() {
            if (this.reconnectTimer) return;
            this.reconnecting = true;
            const delay = Math.min(1000 * 2 ** this.reconnectAttempts, 10000);
            this.reconnectTimer = setTimeout(() => {
                this.reconnectTimer = null;
                this.reconnectAttempts += 1;
                this.connectSocket();
            }, delay);
        },

        send(type, payload) {
            if (this.socket && this.socket.readyState === WebSocket.OPEN) {
                this.socket.send(JSON.stringify({ type, payload }));
                return true;
            }
            return false;
        },

        sendMessage() {
            const content = this.draftMessage.trim();
            if (!content) return;
            const sent = this.send("chat.message", { content });
            if (!sent) {
                this.showSendError("Message non envoyé — connexion perdue. Reconnexion en cours...");
                return;
            }
            this.draftMessage = "";
        },

        showSendError(text) {
            this.sendError = text;
            setTimeout(() => { this.sendError = ""; }, 4000);
        },

        scrollToBottom() {
            if (this.$refs.messageList) {
                this.$refs.messageList.scrollTop = this.$refs.messageList.scrollHeight;
            }
        },

        isNewDay(message, index) {
            if (index === 0) return true;
            const previous = new Date(this.messages[index - 1].created_at);
            const current = new Date(message.created_at);
            return previous.toDateString() !== current.toDateString();
        },

        formatDay(isoDate) {
            const date = new Date(isoDate);
            const today = new Date();
            const yesterday = new Date();
            yesterday.setDate(today.getDate() - 1);
            if (date.toDateString() === today.toDateString()) return "Aujourd'hui";
            if (date.toDateString() === yesterday.toDateString()) return "Hier";
            return date.toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
        },

        formatTime(isoDate) {
            return new Date(isoDate).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
        },

        async handleSignal(message) {
            switch (message.type) {
                case "chat.message":
                    this.messages.push(message.payload);
                    this.$nextTick(() => this.scrollToBottom());
                    break;
                case "call.ring":
                    if (message.payload.caller_id === userId) {
                        // Mon propre appel sortant : je patiente sur "Sonnerie...".
                        this.currentRoomToken = message.payload.room_token;
                        this.inCall = true;
                        this.isCallInitiator = true;
                        this.callStatus = "Sonnerie...";
                    } else {
                        this.incomingCall = true;
                        this.incomingCallerName = message.payload.caller_name;
                        this.incomingRoomToken = message.payload.room_token;
                    }
                    break;
                case "call.accept":
                    if (this.isCallInitiator) {
                        this.callStatus = "En cours";
                        const ready = await this.startLocalAudio();
                        if (!ready) break;
                        const offer = await this.peerConnection.createOffer();
                        await this.peerConnection.setLocalDescription(offer);
                        this.send("webrtc.offer", { sdp: offer, room_token: this.currentRoomToken });
                    }
                    break;
                case "call.decline":
                    this.resetCallState();
                    break;
                case "call.end":
                    this.resetCallState();
                    break;
                case "webrtc.offer":
                    if (!this.peerConnection) {
                        const ready = await this.startLocalAudio();
                        if (!ready) break;
                    }
                    await this.peerConnection.setRemoteDescription(new RTCSessionDescription(message.payload.sdp));
                    const answer = await this.peerConnection.createAnswer();
                    await this.peerConnection.setLocalDescription(answer);
                    this.send("webrtc.answer", { sdp: answer, room_token: this.currentRoomToken });
                    break;
                case "webrtc.answer":
                    await this.peerConnection.setRemoteDescription(new RTCSessionDescription(message.payload.sdp));
                    break;
                case "webrtc.ice_candidate":
                    if (this.peerConnection && message.payload && message.payload.candidate) {
                        await this.peerConnection.addIceCandidate(new RTCIceCandidate(message.payload.candidate));
                    }
                    break;
            }
        },

        startCall() {
            this.callError = "";
            this.send("call.ring", {});
        },

        async acceptCall() {
            this.currentRoomToken = this.incomingRoomToken;
            this.inCall = true;
            this.isCallInitiator = false;
            this.callStatus = "En cours";
            this.incomingCall = false;
            const ready = await this.startLocalAudio();
            if (!ready) return;
            this.send("call.accept", { room_token: this.currentRoomToken });
        },

        declineCall() {
            this.send("call.decline", { room_token: this.incomingRoomToken });
            this.incomingCall = false;
            this.incomingRoomToken = null;
        },

        async startLocalAudio() {
            try {
                this.localStream = await navigator.mediaDevices.getUserMedia({ audio: true });
                this.createPeerConnection();
                return true;
            } catch (error) {
                this.callError = "Impossible d'accéder au microphone. Vérifiez les autorisations.";
                this.resetCallState();
                return false;
            }
        },

        createPeerConnection() {
            this.peerConnection = new RTCPeerConnection({
                iceServers: [{ urls: "stun:stun.l.google.com:19302" }],
            });
            this.localStream.getTracks().forEach((track) => this.peerConnection.addTrack(track, this.localStream));
            this.peerConnection.ontrack = (event) => {
                this.$refs.remoteAudio.srcObject = event.streams[0];
            };
            this.peerConnection.onicecandidate = (event) => {
                if (event.candidate) {
                    this.send("webrtc.ice_candidate", { candidate: event.candidate, room_token: this.currentRoomToken });
                }
            };
        },

        endCall() {
            this.send("call.end", { room_token: this.currentRoomToken });
            this.resetCallState();
        },

        resetCallState() {
            if (this.peerConnection) { this.peerConnection.close(); this.peerConnection = null; }
            if (this.localStream) { this.localStream.getTracks().forEach((track) => track.stop()); this.localStream = null; }
            this.inCall = false;
            this.isCallInitiator = false;
            this.currentRoomToken = null;
            this.callStatus = "";
        },
    };
}
