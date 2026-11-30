// Package protocol defines the fpv-race-pits plugin protocol v1: method names,
// capability and permission identifiers, and the JSON shapes of every
// message. It is the single source of truth shared by the host
// (internal/plugin) and the Go SDK. The normative spec is
// docs/plugins/PROTOCOL.md.
package protocol

import (
	"encoding/json"
	"strconv"
	"strings"
	"time"
)

// Version is the protocol version this package implements ("major.minor").
// Majors are incompatible; minors only add optional fields/methods.
const (
	Version = "1.1"
	Major   = 1
	Minor   = 1
)

// ParseVersion splits "major.minor" (a bare "major" means minor 0).
func ParseVersion(v string) (major, minor int, ok bool) {
	a, b, found := strings.Cut(strings.TrimSpace(v), ".")
	ma, err := strconv.Atoi(a)
	if err != nil || ma < 0 {
		return 0, 0, false
	}
	if !found {
		return ma, 0, true
	}
	mi, err := strconv.Atoi(b)
	if err != nil || mi < 0 {
		return 0, 0, false
	}
	return ma, mi, true
}

// ---- method names ----------------------------------------------------------

// Lifecycle (host → plugin unless noted).
const (
	MethodInitialize      = "initialize"       // request
	MethodInitialized     = "initialized"      // notification
	MethodShutdown        = "shutdown"         // request
	MethodPing            = "ping"             // request, either direction
	MethodEvent           = "event"            // notification: a bus message
	MethodSettingsChanged = "settings.changed" // notification
)

// Plugin → host requests.
const (
	MethodBusPublish        = "bus.publish"
	MethodBusSubscribe      = "bus.subscribe"
	MethodBusUnsubscribe    = "bus.unsubscribe"
	MethodLog               = "log" // notification or request
	MethodSettingsGet       = "settings.get"
	MethodSettingsSet       = "settings.set"
	MethodUIRegisterPanel   = "ui.registerPanel"
	MethodUIUnregisterPanel = "ui.unregisterPanel"
	MethodTimerDetection    = "timer.detection"
	MethodTimerStatus       = "timer.status"
	MethodVideoResult       = "video.result"

	MethodStoreListEvents  = "store.listEvents"
	MethodStoreGetEvent    = "store.getEvent"
	MethodStoreListPilots  = "store.listPilots"
	MethodStoreGetPilot    = "store.getPilot"
	MethodStoreListClubs   = "store.listClubs"
	MethodStoreListStages  = "store.listStages"
	MethodStoreListRounds  = "store.listRounds"
	MethodStoreListRaces   = "store.listRaces"
	MethodStoreGetRace     = "store.getRace"
	MethodStoreListResults = "store.listResults"

	// 1.1: notifications, data feeds and host-mediated HTTP.
	MethodUINotify     = "ui.notify"     // needs the "notifications" permission
	MethodFeedsPublish = "feeds.publish" // a feed declared in contributes.feeds
	MethodNetFetch     = "net.fetch"     // "network" permission + a host in networkHosts
)

// Host → plugin capability requests.
const (
	MethodTimerConnect        = "timer.connect"
	MethodTimerDisconnect     = "timer.disconnect"
	MethodTimerSetFrequencies = "timer.setFrequencies"
	MethodTimerStartDetection = "timer.startDetection"
	MethodTimerEndDetection   = "timer.endDetection"

	MethodFormatGenerate  = "format.generate"
	MethodFormatStandings = "format.standings"
	MethodPointsCalculate = "points.calculate"

	MethodTTSVoices     = "tts.voices"
	MethodTTSSynthesize = "tts.synthesize"
	MethodAIModels      = "ai.models"
	MethodAIComplete    = "ai.complete"

	MethodVideoAttach = "video.attach"
	MethodVideoDetach = "video.detach"
	MethodVideoFrame  = "video.frame" // notification

	MethodPlatformStatus = "platform.status"
	MethodPlatformSync   = "platform.sync"

	MethodHardwareList    = "hardware.list"
	MethodHardwareCommand = "hardware.command"

	// 1.1: event data sync providers ("event-sync").
	MethodSyncListEvents   = "sync.listEvents"
	MethodSyncPreview      = "sync.preview"
	MethodSyncApply        = "sync.apply"
	MethodSyncStatus       = "sync.status"
	MethodSyncApplyChanges = "sync.applyChanges"
	MethodSyncPush         = "sync.push"
	MethodSyncUnlink       = "sync.unlink"

	// 1.1: scene sources ("scene-source"): extra template variables for the
	// URL scenes a plugin contributes (optional).
	MethodScenesVariables = "scenes.variables"

	// 1.1: an inbound webhook declared in contributes.webhooks arrived.
	MethodWebhookPrefix = "webhook." // "webhook.<id>"
)

// ---- capabilities & permissions --------------------------------------------

// Capabilities a plugin may provide.
const (
	CapTimer          = "timer"
	CapEvents         = "events"
	CapRaceFormat     = "race-format"
	CapPoints         = "points"
	CapVoice          = "voice"
	CapAI             = "ai"
	CapAudio          = "audio"
	CapVideoSource    = "video-source"
	CapVideoProcessor = "video-processor"
	CapUI             = "ui"
	CapPlatform       = "platform"
	CapHardware       = "hardware"
	// 1.1
	CapEventSync   = "event-sync"   // sync.* (list remote events, preview, apply, push back)
	CapSceneSource = "scene-source" // contributes.sceneSources (+ optional scenes.variables)
)

// Capabilities lists every known capability.
var Capabilities = []string{CapTimer, CapEvents, CapRaceFormat, CapPoints, CapVoice, CapAI,
	CapAudio, CapVideoSource, CapVideoProcessor, CapUI, CapPlatform, CapHardware, CapEventSync, CapSceneSource}

// Permissions a plugin may request.
const (
	PermNetwork    = "network"
	PermSerial     = "serial"
	PermFiles      = "files"
	PermVideo      = "video"
	PermAudio      = "audio"
	PermStoreWrite = "store.write"
	// 1.1
	PermStoreRead     = "store.read"    // store.* reads (events, pilots, races, results)
	PermNotifications = "notifications" // ui.notify toasts
	PermSyncWrite     = "sync.write"    // an event-sync provider may create and change events, pilots and rounds
)

// Permissions lists every known permission.
var Permissions = []string{PermNetwork, PermSerial, PermFiles, PermVideo, PermAudio, PermStoreWrite,
	PermStoreRead, PermNotifications, PermSyncWrite}

// ---- topics ----------------------------------------------------------------

// Well-known bus topics produced by the host for plugin-originated data.
const (
	TopicTimerDetection = "timer.detection"
	TopicTimerStatus    = "timer.status"
	TopicVideoResult    = "video.result"
	TopicPluginStatus   = "plugins.status"
)

// PluginTopicPrefix returns "plugin.<id>." — the namespace every plugin may
// publish to without declaring it.
func PluginTopicPrefix(id string) string { return "plugin." + id + "." }

// ValidTopicPattern reports whether p is a valid subscribe/publish pattern:
// "*", an exact topic "a.b", or a prefix wildcard "a.b.*".
func ValidTopicPattern(p string) bool {
	if p == "*" {
		return true
	}
	p = strings.TrimSuffix(p, ".*")
	if p == "" || len(p) > 200 {
		return false
	}
	for _, seg := range strings.Split(p, ".") {
		if seg == "" {
			return false
		}
		for _, r := range seg {
			if !(r == '-' || r == '_' || r >= 'a' && r <= 'z' || r >= 'A' && r <= 'Z' || r >= '0' && r <= '9') {
				return false
			}
		}
	}
	return true
}

// MatchTopic reports whether topic matches pattern ("*", exact, or "a.*"
// which matches any topic strictly under "a.").
func MatchTopic(pattern, topic string) bool {
	if pattern == "*" {
		return true
	}
	if prefix, ok := strings.CutSuffix(pattern, "*"); ok {
		return strings.HasPrefix(topic, prefix) && len(topic) > len(prefix)
	}
	return pattern == topic
}

// MatchAny reports whether topic matches any pattern.
func MatchAny(patterns []string, topic string) bool {
	for _, p := range patterns {
		if MatchTopic(p, topic) {
			return true
		}
	}
	return false
}

// ---- lifecycle -------------------------------------------------------------

// HostInfo identifies the host application.
type HostInfo struct {
	Name    string `json:"name"`    // "fpv-race-pits"
	Version string `json:"version"` // semver
	OS      string `json:"os"`      // GOOS values: windows, darwin, linux
	Arch    string `json:"arch"`    // GOARCH values: amd64, arm64
	// APIURL is the host's local HTTP base URL (e.g. "http://127.0.0.1:8055"),
	// if the plugin wants to use the public REST/SSE API directly.
	APIURL string `json:"apiUrl,omitempty"`
}

// PluginInstance tells a plugin about itself.
type PluginInstance struct {
	ID      string `json:"id"`
	Version string `json:"version"`
	Dir     string `json:"dir,omitempty"`     // install folder (read-only by convention)
	DataDir string `json:"dataDir,omitempty"` // private writable folder
}

// InitializeParams is sent by the host as the first request.
type InitializeParams struct {
	ProtocolVersion string          `json:"protocolVersion"`
	Host            HostInfo        `json:"host"`
	Plugin          PluginInstance  `json:"plugin"`
	Transport       string          `json:"transport"`   // "stdio" | "websocket"
	Permissions     []string        `json:"permissions"` // granted
	Settings        json.RawMessage `json:"settings"`    // current values (defaults applied)
	Locale          string          `json:"locale,omitempty"`
}

// InitializeResult is the plugin's reply.
type InitializeResult struct {
	ProtocolVersion string `json:"protocolVersion"`
	// Capabilities maps each provided capability to its details object
	// (e.g. TimerInfo for "timer"). Must be a subset of the manifest's.
	Capabilities map[string]json.RawMessage `json:"capabilities"`
	// Subscribe adds topic patterns to the manifest's subscribe list.
	Subscribe []string `json:"subscribe,omitempty"`
}

// Event is the params of the "event" notification: one bus message.
type Event struct {
	Seq   uint64          `json:"seq"`
	Time  time.Time       `json:"time"`
	Topic string          `json:"topic"`
	Data  json.RawMessage `json:"data,omitempty"`
}

// ShutdownParams is sent with "shutdown".
type ShutdownParams struct {
	Reason string `json:"reason,omitempty"` // "disable" | "restart" | "exit" | "update"
}

// ---- core plugin → host ----------------------------------------------------

// PublishParams is bus.publish.
type PublishParams struct {
	Topic string          `json:"topic"`
	Data  json.RawMessage `json:"data,omitempty"`
}

// PublishResult is the bus sequence number assigned.
type PublishResult struct {
	Seq uint64 `json:"seq"`
}

// SubscribeParams is bus.subscribe / bus.unsubscribe.
type SubscribeParams struct {
	Topics []string `json:"topics"`
}

// SubscribeResult returns the full active pattern list.
type SubscribeResult struct {
	Topics []string `json:"topics"`
}

// Log levels.
const (
	LevelDebug = "debug"
	LevelInfo  = "info"
	LevelWarn  = "warn"
	LevelError = "error"
)

// LogParams is "log".
type LogParams struct {
	Level   string         `json:"level"`
	Message string         `json:"message"`
	Fields  map[string]any `json:"fields,omitempty"`
}

// SettingsSetParams is settings.set: Values are merged (top-level keys) into
// the stored settings, then validated against the manifest schema.
type SettingsSetParams struct {
	Values json.RawMessage `json:"values"`
}

// IDParams is used by store.get* and store.list* scoped to an event.
type IDParams struct {
	ID string `json:"id"`
}

// Panel describes a UI panel.
type Panel struct {
	ID    string `json:"id"`
	Title string `json:"title"`
	// Exactly one of URL (served by the plugin, e.g. http://127.0.0.1:port/)
	// or Path (relative to the manifest's ui.static folder).
	URL  string `json:"url,omitempty"`
	Path string `json:"path,omitempty"`
	// Placement: "operator" (fluid page), "stage" (scaled 1920x1080 canvas),
	// "overlay" (transparent OBS overlay), "setup" (settings tab), "widget"
	// (dashboard tile).
	Placement string `json:"placement,omitempty"`
	Width     int    `json:"width,omitempty"`  // design size in canvas px (stage/overlay/widget)
	Height    int    `json:"height,omitempty"` //
	Icon      string `json:"icon,omitempty"`
}

// ---- timer -----------------------------------------------------------------

// TimerInfo is the "timer" capability details.
type TimerInfo struct {
	// Name shown in the timer list, e.g. "LapRF 8-way".
	Name string `json:"name,omitempty"`
	// MaxChannels the hardware can time at once (0 = unlimited).
	MaxChannels int `json:"maxChannels,omitempty"`
	// Features: "rssi", "frequencies" (host may set frequencies),
	// "raceControl" (timer can start/stop races itself), "voltage",
	// "split" (can act as a sector gate), "manual".
	Features []string `json:"features,omitempty"`
}

// TimerConnectParams is timer.connect.
type TimerConnectParams struct {
	// Role: "primary" | "split" | "raceControl".
	Role string `json:"role"`
	// TimerIndex: 0 primary, 1..N split gates.
	TimerIndex int `json:"timerIndex"`
}

// Frequency is one timed seat.
type Frequency struct {
	Seat         int    `json:"seat"` // 0-based node/receiver index
	FrequencyMHz int    `json:"frequencyMHz"`
	ChannelID    string `json:"channelId,omitempty"`
	Band         string `json:"band,omitempty"`
	Channel      int    `json:"channel,omitempty"`
	PilotID      string `json:"pilotId,omitempty"`
	Sensitivity  int    `json:"sensitivity,omitempty"` // pilot sensitivity %, 0 = default
}

// SetFrequenciesParams is timer.setFrequencies.
type SetFrequenciesParams struct {
	Frequencies []Frequency `json:"frequencies"`
}

// StartDetectionParams is timer.startDetection.
type StartDetectionParams struct {
	RaceID string    `json:"raceId,omitempty"`
	Start  time.Time `json:"start"` // race start wall time (host clock)
	// Staggered: hardware should not expect a common start.
	Staggered bool `json:"staggered,omitempty"`
	// MinLapMs is the event min lap time; timers may use it to debounce.
	MinLapMs int64 `json:"minLapMs,omitempty"`
}

// Detection is timer.detection (plugin → host).
type Detection struct {
	Seat         int    `json:"seat"`
	FrequencyMHz int    `json:"frequencyMHz,omitempty"`
	PilotID      string `json:"pilotId,omitempty"` // if the timer knows (e.g. transponder)
	// Time is the wall-clock time of the pass. Zero = host receive time.
	Time time.Time `json:"time,omitempty"`
	// TimerTimeMs is the timer's own clock, if it has one (for drift
	// correction / marshalling).
	TimerTimeMs *int64 `json:"timerTimeMs,omitempty"`
	Peak        int    `json:"peak,omitempty"` // RSSI peak
	// TimerIndex overrides the connected index (0 primary, 1..N split).
	TimerIndex *int `json:"timerIndex,omitempty"`
}

// TimerStatus is timer.status (plugin → host).
type TimerStatus struct {
	Connected bool   `json:"connected"`
	State     string `json:"state,omitempty"` // "idle" | "detecting" | "error" | ...
	Message   string `json:"message,omitempty"`
	// RSSI current values per seat.
	RSSI    []SeatValue `json:"rssi,omitempty"`
	Voltage float64     `json:"voltage,omitempty"`
}

// SeatValue is a per-seat reading.
type SeatValue struct {
	Seat  int     `json:"seat"`
	Value float64 `json:"value"`
}

// ---- race-format (mirrors the classic Lua generate() format scripts) -------------------

// FormatRound is the "round" argument of generate(). Field names match the
// classic Lua table keys so existing format scripts port 1:1.
type FormatRound struct {
	Number       int    `json:"number"`
	Name         string `json:"name"`
	EventType    string `json:"event_type"`
	GameTypeName string `json:"game_type_name"`
	StageIndex   int    `json:"stage_index"`
	// Extra ids (not in the classic tables): useful for store.* lookups.
	ID      string `json:"id,omitempty"`
	EventID string `json:"event_id,omitempty"`
	StageID string `json:"stage_id,omitempty"`
}

// FormatPilot is an entry of "pilots".
type FormatPilot struct {
	ID   string `json:"id"`
	Name string `json:"name"`
}

// FormatChannel is an entry of "channels".
type FormatChannel struct {
	ID             string `json:"id"`
	Name           string `json:"name"`
	Band           string `json:"band"`
	BandType       string `json:"band_type"`
	ChannelGroupID *int   `json:"channel_group_id"`
	FrequencyMHz   int    `json:"frequency_mhz,omitempty"` // not in the classic tables
}

// FormatOptions is "options".
type FormatOptions struct {
	MaxPilotsPerRace int `json:"max_pilots_per_race"`
	TargetLaps       int `json:"target_laps"`
	PBLaps           int `json:"pb_laps"`
	// Stage holds the stage's free-form options (not in the classic tables).
	Stage map[string]any `json:"stage,omitempty"`
}

// GenerateParams is format.generate: generate(round, pilots, channels, options).
type GenerateParams struct {
	Format   string          `json:"format,omitempty"` // format id when a plugin offers several
	Round    FormatRound     `json:"round"`
	Pilots   []FormatPilot   `json:"pilots"`
	Channels []FormatChannel `json:"channels"`
	Options  FormatOptions   `json:"options"`
}

// FormatRace is one race in a generate() result. The host assigns channels
// (preserving previous channels where possible) exactly like classic format scripts, unless
// Channels is given.
type FormatRace struct {
	Pilots     []string `json:"pilots"`
	Channels   []string `json:"channels,omitempty"` // optional, same index as Pilots
	Bracket    string   `json:"bracket,omitempty"`
	TargetLaps int      `json:"target_laps,omitempty"`
}

// GenerateResult is the reply to format.generate. Round (optional) may change
// name / event_type / game_type_name, like the classic ApplyRoundTable.
type GenerateResult struct {
	Round *FormatRound `json:"round,omitempty"`
	Races []FormatRace `json:"races"`
}

// FormatInfo is the "race-format" capability details.
type FormatInfo struct {
	Formats []FormatDescriptor `json:"formats"`
}

// FormatDescriptor names one format a plugin offers.
type FormatDescriptor struct {
	ID           string `json:"id"`
	Name         string `json:"name"`
	Description  string `json:"description,omitempty"`
	HasStandings bool   `json:"hasStandings,omitempty"`
}

// StandingsParams is format.standings.
type StandingsParams struct {
	Format  string        `json:"format,omitempty"`
	Pilots  []FormatPilot `json:"pilots"`
	Options FormatOptions `json:"options"`
}

// StandingsResult mirrors the classic standings() table.
type StandingsResult struct {
	Headings []string       `json:"headings"`
	Rows     []StandingsRow `json:"rows"`
}

// StandingsRow is one standings line.
type StandingsRow struct {
	Name    string   `json:"name"`
	PilotID string   `json:"pilot_id,omitempty"`
	Values  []string `json:"values"`
}

// ---- points ----------------------------------------------------------------

// PointsParams is points.calculate for one race.
type PointsParams struct {
	EventID string          `json:"eventId"`
	RaceID  string          `json:"raceId"`
	Results []PointsRaceRow `json:"results"`
}

// PointsRaceRow is a pilot's race outcome before points.
type PointsRaceRow struct {
	PilotID      string `json:"pilotId"`
	Position     int    `json:"position"`
	LapsFinished int    `json:"lapsFinished"`
	TimeMs       int64  `json:"timeMs"`
	BestLapMs    int64  `json:"bestLapMs,omitempty"`
	DNF          bool   `json:"dnf"`
}

// PointsResult assigns points.
type PointsResult struct {
	Points []PilotPoints `json:"points"`
}

// PilotPoints is one pilot's points.
type PilotPoints struct {
	PilotID string `json:"pilotId"`
	Points  int    `json:"points"`
}

// ---- voice -----------------------------------------------------------------

// Voice describes a TTS voice.
type Voice struct {
	ID       string `json:"id"`
	Name     string `json:"name"`
	Language string `json:"language,omitempty"` // BCP-47
	Gender   string `json:"gender,omitempty"`
}

// VoicesResult is tts.voices.
type VoicesResult struct {
	Voices []Voice `json:"voices"`
}

// SynthesizeParams is tts.synthesize.
type SynthesizeParams struct {
	Text       string  `json:"text"`
	Voice      string  `json:"voice,omitempty"`
	SSML       bool    `json:"ssml,omitempty"`
	Rate       float64 `json:"rate,omitempty"`   // 1.0 = normal
	Format     string  `json:"format,omitempty"` // "wav" (default) | "pcm_s16le"
	SampleRate int     `json:"sampleRate,omitempty"`
	// ReturnPath asks the plugin to write the audio to a file and return its
	// path instead of inline base64 (for long audio).
	ReturnPath bool `json:"returnPath,omitempty"`
}

// SynthesizeResult carries audio inline (Audio, base64 in JSON) or by Path.
type SynthesizeResult struct {
	Format     string `json:"format"`
	SampleRate int    `json:"sampleRate"`
	Channels   int    `json:"channels"`
	Audio      []byte `json:"audio,omitempty"`
	Path       string `json:"path,omitempty"`
	DurationMs int64  `json:"durationMs,omitempty"`
}

// ---- ai --------------------------------------------------------------------

// AIMessage is one chat message.
type AIMessage struct {
	Role    string `json:"role"` // "user" | "assistant"
	Content string `json:"content"`
}

// AICompleteParams is ai.complete.
type AICompleteParams struct {
	Model       string      `json:"model,omitempty"`
	System      string      `json:"system,omitempty"`
	Messages    []AIMessage `json:"messages"`
	MaxTokens   int         `json:"maxTokens,omitempty"`
	Temperature *float64    `json:"temperature,omitempty"`
	// JSON asks for a JSON-object answer.
	JSON bool `json:"json,omitempty"`
}

// AICompleteResult is the answer.
type AICompleteResult struct {
	Text  string  `json:"text"`
	Model string  `json:"model,omitempty"`
	Usage AIUsage `json:"usage,omitempty"`
}

// AIUsage counts tokens.
type AIUsage struct {
	InputTokens  int `json:"inputTokens,omitempty"`
	OutputTokens int `json:"outputTokens,omitempty"`
}

// ---- video-processor -------------------------------------------------------

// VideoAttachParams is video.attach: start processing a stream. The frames
// live in a shared-memory ring at Path (see sdk/go/framering and PROTOCOL.md).
type VideoAttachParams struct {
	StreamID string  `json:"streamId"`
	Path     string  `json:"path"`
	Width    int     `json:"width"`
	Height   int     `json:"height"`
	PixFmt   string  `json:"pixfmt"`
	FPS      float64 `json:"fps"`
	Slots    int     `json:"slots"`
}

// VideoFrame is the video.frame notification: a new frame is ready.
type VideoFrame struct {
	StreamID string `json:"streamId"`
	Seq      uint64 `json:"seq"`
	Slot     int    `json:"slot"`
}

// VideoResult is video.result (plugin → host).
type VideoResult struct {
	StreamID   string           `json:"streamId"`
	Seq        uint64           `json:"seq"`
	Detections []VideoDetection `json:"detections"`
}

// VideoDetection is one detected object. Box is normalised 0..1.
type VideoDetection struct {
	Label   string         `json:"label"`
	Score   float64        `json:"score"`
	Box     Box            `json:"box"`
	TrackID string         `json:"trackId,omitempty"`
	Attrs   map[string]any `json:"attrs,omitempty"`
}

// Box is a normalised rectangle.
type Box struct {
	X float64 `json:"x"`
	Y float64 `json:"y"`
	W float64 `json:"w"`
	H float64 `json:"h"`
}

// VideoProcessorInfo is the "video-processor" capability details.
type VideoProcessorInfo struct {
	PixFmts []string `json:"pixfmts"`          // accepted formats, preferred first
	Width   int      `json:"width,omitempty"`  // preferred size (0 = any)
	Height  int      `json:"height,omitempty"` //
	MaxFPS  float64  `json:"maxFps,omitempty"`
	Labels  []string `json:"labels,omitempty"`
}

// ---- 1.1: notifications, feeds, net.fetch ----------------------------------

// NotifyParams is ui.notify: a toast in the fpv-race-pits app.
type NotifyParams struct {
	Level   string `json:"level,omitempty"` // info (default) | success | warning | error
	Title   string `json:"title,omitempty"`
	Message string `json:"message"`
	// Link is an in-app path (e.g. "/settings/plugins/<id>") to open.
	Link string `json:"link,omitempty"`
}

// FeedPublishParams is feeds.publish: the latest value of a data feed that
// custom views can bind a widget to.
type FeedPublishParams struct {
	Feed string          `json:"feed"`
	Data json.RawMessage `json:"data"`
}

// FetchParams is net.fetch: the host makes the HTTP request (only to hosts
// the manifest lists in networkHosts; never to private addresses unless the
// host is listed literally).
type FetchParams struct {
	Method  string            `json:"method,omitempty"` // GET default
	URL     string            `json:"url"`
	Headers map[string]string `json:"headers,omitempty"`
	Body    string            `json:"body,omitempty"` // text body
	// BodyBase64 is a binary body (instead of Body).
	BodyBase64 string `json:"bodyBase64,omitempty"`
	TimeoutMs  int    `json:"timeoutMs,omitempty"`
}

// FetchResult is the reply to net.fetch (bodies over 4 MB are cut).
type FetchResult struct {
	Status  int               `json:"status"`
	Headers map[string]string `json:"headers"`
	Body    string            `json:"body"`
	// BodyBase64 is set instead of Body when the reply is not text.
	BodyBase64 string `json:"bodyBase64,omitempty"`
}

// ---- 1.1: event sync -------------------------------------------------------

// SyncListParams is sync.listEvents.
type SyncListParams struct {
	Search string `json:"search,omitempty"`
	From   string `json:"from,omitempty"`   // YYYY-MM-DD
	To     string `json:"to,omitempty"`     // YYYY-MM-DD
	Status string `json:"status,omitempty"` // upcoming | past | linked | all
}

// SyncRemoteEvent is one event the remote system offers.
type SyncRemoteEvent struct {
	RemoteID string `json:"remoteId"`
	Name     string `json:"name"`
	Date     string `json:"date,omitempty"`
	EndDate  string `json:"endDate,omitempty"`
	Club     string `json:"club,omitempty"`
	Venue    string `json:"venue,omitempty"`
	Status   string `json:"status,omitempty"` // upcoming | today | past
	Pilots   int    `json:"pilots"`
	Rounds   int    `json:"rounds"`
	Current  bool   `json:"current,omitempty"`
	// EventID is the local event it is linked with (null = none).
	EventID   *string `json:"eventId"`
	EventName string  `json:"eventName,omitempty"`
}

// SyncListResult is the reply to sync.listEvents.
type SyncListResult struct {
	Events    []SyncRemoteEvent `json:"events"`
	Suggested string            `json:"suggested,omitempty"`
}

// SyncTarget names a remote event and (optionally) the local event to sync into.
type SyncTarget struct {
	RemoteID string `json:"remoteId"`
	EventID  string `json:"eventId,omitempty"`
}

// SyncEventParams names a local event.
type SyncEventParams struct {
	EventID string `json:"eventId"`
	// Version is the change set the director reviewed (sync.applyChanges).
	Version int `json:"version,omitempty"`
}

// SyncPreviewPilot is a remote entrant and how it maps to a pilot here.
type SyncPreviewPilot struct {
	Name         string `json:"name"`
	Class        string `json:"class,omitempty"`
	Match        string `json:"match"` // linked | callsign | close | ambiguous | new
	PilotName    string `json:"pilotName,omitempty"`
	Video        string `json:"video,omitempty"` // Analog | HDZero | DJI | Walksnail …
	Band         string `json:"band,omitempty"`
	Channel      string `json:"channel,omitempty"`
	FrequencyMHz int    `json:"frequencyMHz,omitempty"`
	Scratched    bool   `json:"scratched,omitempty"`
}

// SyncPreviewClass is a class the sync creates or links.
type SyncPreviewClass struct {
	Name   string `json:"name"`
	Action string `json:"action"` // create | link
}

// SyncPreviewSeat is a pilot's seat in a pre-seeded heat.
type SyncPreviewSeat struct {
	Pilot        string `json:"pilot"`
	Channel      string `json:"channel,omitempty"`
	FrequencyMHz int    `json:"frequencyMHz,omitempty"`
}

// SyncPreviewHeat is a heat (race) the sync creates.
type SyncPreviewHeat struct {
	Name  string            `json:"name"`
	Seats []SyncPreviewSeat `json:"seats"`
}

// SyncPreviewRound is a block of the round plan.
type SyncPreviewRound struct {
	Name    string            `json:"name"`
	Stage   string            `json:"stage"` // practice | time_trial | qualifying | final
	Class   string            `json:"class,omitempty"`
	Format  string            `json:"format"` // plain words
	Creates int               `json:"creates"`
	Heats   []SyncPreviewHeat `json:"heats"`
	// HeatsNote says where heats come from when none are pre-seeded.
	HeatsNote string `json:"heatsNote,omitempty"`
}

// SyncChange is one change, described.
type SyncChange struct {
	Op          string `json:"op"`
	Description string `json:"description"`
	Skipped     bool   `json:"skipped,omitempty"`
	Reason      string `json:"reason,omitempty"`
}

// SyncPreview is the reply to sync.preview: what an apply would do.
type SyncPreview struct {
	RemoteID  string             `json:"remoteId"`
	Name      string             `json:"name"`
	Date      string             `json:"date,omitempty"`
	Version   int                `json:"version"`
	EventID   *string            `json:"eventId"`
	EventName string             `json:"eventName"`
	Linked    bool               `json:"linked"`
	Counts    map[string]int     `json:"counts"`
	Classes   []SyncPreviewClass `json:"classes"`
	Pilots    []SyncPreviewPilot `json:"pilots"`
	Rounds    []SyncPreviewRound `json:"rounds"`
	Changes   []SyncChange       `json:"changes"`
	Warnings  []string           `json:"warnings"`
}

// SyncState is the reply to sync.apply, sync.status and sync.applyChanges.
type SyncState struct {
	EventID    string     `json:"eventId"`
	RemoteID   string     `json:"remoteId"`
	RemoteName string     `json:"remoteName"`
	Version    int        `json:"version"`
	LinkedAt   *time.Time `json:"linkedAt,omitempty"`
	AppliedAt  *time.Time `json:"appliedAt,omitempty"`
	CheckedAt  *time.Time `json:"checkedAt,omitempty"`
	// Incoming are changes made on the remote side, waiting for review
	// ("N changes from AUFPV").
	Incoming        []SyncChange `json:"incoming"`
	IncomingVersion int          `json:"incomingVersion,omitempty"`
	// Outgoing are changes made here, waiting to be sent.
	Outgoing  []SyncChange `json:"outgoing"`
	Conflict  string       `json:"conflict,omitempty"`
	LastError string       `json:"lastError,omitempty"`
	Summary   string       `json:"summary"`
}
