function teleconsultationRoom(roomToken, isInitiator) {
    return {
        connected: false,
        muted: false,
        cameraOff: false,
        draftMessage: "",
        messages: [],
        socket: null,
        peerConnection: null,
        localStream: null,

        init() {
            this.connectSocket();
            this.startLocalMedia();
        },

        connectSocket() {
            const protocol = window.location.protocol === "https:" ? "wss" : "ws";
            this.socket = new WebSocket(`${protocol}://${window.location.host}/ws/teleconsultation/${roomToken}/`);

            this.socket.addEventListener("open", () => {
                this.connected = true;
                this.socket.send(JSON.stringify({ type: "session.ready" }));
            });
            this.socket.addEventListener("close", () => { this.connected = false; });
            this.socket.addEventListener("message", (event) => this.handleSignal(JSON.parse(event.data)));
        },

        async startLocalMedia() {
            this.localStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
            this.$refs.localVideo.srcObject = this.localStream;
            this.createPeerConnection();
        },

        createPeerConnection() {
            this.peerConnection = new RTCPeerConnection({
                iceServers: [{ urls: "stun:stun.l.google.com:19302" }],
            });

            this.localStream.getTracks().forEach((track) => this.peerConnection.addTrack(track, this.localStream));

            this.peerConnection.ontrack = (event) => {
                this.$refs.remoteVideo.srcObject = event.streams[0];
            };

            this.peerConnection.onicecandidate = (event) => {
                if (event.candidate) {
                    this.send("webrtc.ice_candidate", { candidate: event.candidate });
                }
            };
        },

        async handleSignal(message) {
            switch (message.type) {
                case "session.ready":
                    await this.maybeInitiateOffer();
                    break;
                case "webrtc.offer":
                    await this.peerConnection.setRemoteDescription(new RTCSessionDescription(message.payload.sdp));
                    const answer = await this.peerConnection.createAnswer();
                    await this.peerConnection.setLocalDescription(answer);
                    this.send("webrtc.answer", { sdp: answer });
                    break;
                case "webrtc.answer":
                    await this.peerConnection.setRemoteDescription(new RTCSessionDescription(message.payload.sdp));
                    break;
                case "webrtc.ice_candidate":
                    if (message.payload && message.payload.candidate) {
                        await this.peerConnection.addIceCandidate(new RTCIceCandidate(message.payload.candidate));
                    }
                    break;
                case "chat.message":
                    this.messages.push(message.payload);
                    this.$nextTick(() => {
                        this.$refs.messageList.scrollTop = this.$refs.messageList.scrollHeight;
                    });
                    break;
                case "session.end":
                    window.location.reload();
                    break;
            }
        },

        async maybeInitiateOffer() {
            if (isInitiator) {
                const offer = await this.peerConnection.createOffer();
                await this.peerConnection.setLocalDescription(offer);
                this.send("webrtc.offer", { sdp: offer });
            }
        },

        send(type, payload) {
            if (this.socket && this.socket.readyState === WebSocket.OPEN) {
                this.socket.send(JSON.stringify({ type, payload }));
            }
        },

        sendMessage() {
            if (!this.draftMessage.trim()) return;
            this.send("chat.message", { content: this.draftMessage });
            this.draftMessage = "";
        },

        toggleMute() {
            this.muted = !this.muted;
            this.localStream.getAudioTracks().forEach((track) => { track.enabled = !this.muted; });
        },

        toggleCamera() {
            this.cameraOff = !this.cameraOff;
            this.localStream.getVideoTracks().forEach((track) => { track.enabled = !this.cameraOff; });
        },

        endCall() {
            this.send("session.end", {});
            if (this.peerConnection) this.peerConnection.close();
            if (this.localStream) this.localStream.getTracks().forEach((track) => track.stop());
            window.location.reload();
        },
    };
}
