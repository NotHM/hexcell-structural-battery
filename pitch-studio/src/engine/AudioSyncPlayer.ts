/**
 * Browser HTMLAudioElement sync driver for DirectorController.
 * - Preloads next clip for gapless act/beat playback
 * - Exposes authoritative clip currentTime when actively playing
 * - Degrades cleanly in headless / muted / autoplay-blocked environments
 */
export class AudioSyncPlayer {
  private audio: HTMLAudioElement | null = null;
  private preloadAudio: HTMLAudioElement | null = null;
  private currentClipId: string | null = null;
  private currentUrl: string | null = null;
  private muted = false;
  private volume = 0.92;
  private clipFailed = new Set<string>();
  private playingActive = false;

  constructor() {
    if (typeof window !== 'undefined' && typeof Audio !== 'undefined') {
      this.audio = new Audio();
      this.audio.preload = 'auto';
      this.audio.volume = this.volume;
      this.audio.addEventListener('error', () => {
        if (this.currentClipId) {
          this.clipFailed.add(this.currentClipId);
        }
        this.playingActive = false;
      });
      this.audio.addEventListener('ended', () => {
        this.playingActive = false;
      });
      this.preloadAudio = new Audio();
      this.preloadAudio.preload = 'auto';
    }
  }

  public setMuted(muted: boolean): void {
    this.muted = muted;
    if (this.audio) {
      this.audio.muted = muted;
    }
  }

  public setVolume(volume: number): void {
    this.volume = Math.max(0, Math.min(1, volume));
    if (this.audio) {
      this.audio.volume = this.volume;
    }
  }

  public preload(url: string | null): void {
    if (!this.preloadAudio || !url || url === this.currentUrl) return;
    if (this.preloadAudio.src.endsWith(url.replace(/^\.\//, ''))) return;
    this.preloadAudio.src = url;
  }

  public sync(
    clipId: string | null,
    url: string | null,
    localTimeS: number,
    shouldPlay: boolean,
  ): void {
    if (!this.audio) return;

    if (!clipId || !url || this.clipFailed.has(clipId)) {
      if (!this.audio.paused) this.audio.pause();
      this.playingActive = false;
      return;
    }

    const clipChanged = clipId !== this.currentClipId || url !== this.currentUrl;
    if (clipChanged) {
      this.currentClipId = clipId;
      this.currentUrl = url;
      this.audio.src = url;
      this.audio.muted = this.muted;
      this.audio.volume = this.volume;
      try {
        this.audio.currentTime = Math.max(0, localTimeS);
      } catch {
        // Ignore seek before metadata loaded
      }
    } else if (
      this.audio.readyState >= 1 &&
      Math.abs(this.audio.currentTime - localTimeS) > 0.35
    ) {
      try {
        this.audio.currentTime = Math.max(0, localTimeS);
      } catch {
        // Ignore transient seek errors
      }
    }

    if (shouldPlay) {
      if (this.audio.paused && !this.audio.ended) {
        const playPromise = this.audio.play();
        if (playPromise && typeof playPromise.then === 'function') {
          playPromise
            .then(() => {
              this.playingActive = true;
            })
            .catch(() => {
              // Autoplay blocked or missing audio codec — synthetic clock takes over smoothly
              this.playingActive = false;
            });
        }
      }
    } else if (!this.audio.paused) {
      this.audio.pause();
      this.playingActive = false;
    }
  }

  /**
   * Returns authoritative audio time for the active clip if HTMLAudioElement is
   * actively playing and synced; otherwise null so synthetic dtS drives smoothly.
   */
  public getAuthoritativeClock(expectedClipId: string | null): number | null {
    if (!this.audio || !this.playingActive || !expectedClipId) return null;
    if (this.currentClipId !== expectedClipId) return null;
    if (this.audio.paused || this.audio.ended || this.audio.readyState < 2) return null;
    return this.audio.currentTime;
  }

  public dispose(): void {
    if (this.audio) {
      this.audio.pause();
      this.audio.src = '';
    }
    if (this.preloadAudio) {
      this.preloadAudio.src = '';
    }
  }
}
