package fpvracepits

import (
	"context"
	"encoding/json"
	"errors"

	"github.com/bob9/fpv-race-pits-plugins/sdk/go/protocol"
	"github.com/bob9/fpv-race-pits-plugins/sdk/go/rpc"
)

// Club history sources and pronunciation sites (protocol 1.2): the app's club
// history lists a plugin's site next to fpv-race-pits.com (OnHistory), and the
// laptop keeps pilots' name pronunciations the same on it (OnPronouncePush,
// PronounceFromSite, PronounceFlush).

// Re-exported types.
type (
	HistoryClub      = protocol.HistoryClub
	HistoryPastEvent = protocol.HistoryPastEvent
	HistoryResults   = protocol.HistoryResults
	HistoryPilot     = protocol.HistoryPilot
	HistoryStanding  = protocol.HistoryStanding
	HistoryRow       = protocol.HistoryRow
	HistoryRound     = protocol.HistoryRound
	HistoryHeat      = protocol.HistoryHeat
	HistoryEntry     = protocol.HistoryEntry
	PronounceChange  = protocol.PronounceChange
)

// Errors a history source or pronunciation site answers with (the SDK turns
// them into the protocol's codes).
var (
	// ErrNoSuchClub: the club (or race day) isn't one this laptop can read
	// there.
	ErrNoSuchClub = errors.New("fpvracepits: no such club or race day")
	// ErrHistoryNotShared: the site doesn't share that race day's results
	// with the app (yet).
	ErrHistoryNotShared = errors.New("fpvracepits: the site doesn't share those results with the app")
	// ErrPilotNotThere: the pilot isn't on the site (not a member of a club
	// this laptop is signed in to there): nothing to tell it. Any other
	// error — the site can't be reached — keeps the change waiting.
	ErrPilotNotThere = errors.New("fpvracepits: this pilot isn't on that site")
)

// HistoryProvider answers the app's club history for the plugin's sources
// (contributes.historySources). caller says who looks (answer in its Lang).
type HistoryProvider interface {
	// Clubs this laptop can read on the source.
	Clubs(ctx context.Context, source string, caller *Caller) ([]HistoryClub, error)
	// Past is a club's race days that are over, newest first, from offset;
	// more = there are older ones.
	Past(ctx context.Context, source, clubKey string, offset int, caller *Caller) (events []HistoryPastEvent, more bool, err error)
	// Results is one race day's results; set LocalPilotID for the pilots
	// this laptop has (matched by the site's own pilot id, never by name).
	Results(ctx context.Context, source, clubKey, eventID string, caller *Caller) (HistoryResults, error)
}

// siteErr turns the sentinel errors into the protocol's codes.
func siteErr(err error) error {
	switch {
	case err == nil:
		return nil
	case errors.Is(err, ErrNoSuchClub), errors.Is(err, ErrPilotNotThere):
		return &rpc.Error{Code: rpc.CodeNotFound, Message: err.Error()}
	case errors.Is(err, ErrHistoryNotShared):
		msg := err.Error()
		if err == ErrHistoryNotShared {
			msg = "" // the app says it in the reader's words
		}
		return &rpc.Error{Code: rpc.CodeNotSupported, Message: msg}
	}
	return err
}

// OnHistory answers history.clubs, history.past and history.results. Answer
// within 30 seconds (the clubs within 10).
func (p *Plugin) OnHistory(h HistoryProvider) {
	p.Handle(protocol.MethodHistoryClubs, func(ctx context.Context, params json.RawMessage) (any, error) {
		var q protocol.HistoryClubsParams
		if err := json.Unmarshal(params, &q); err != nil {
			return nil, rpc.Errorf(rpc.CodeInvalidParams, "history.clubs: %v", err)
		}
		clubs, err := h.Clubs(ctx, q.Source, q.Caller)
		if err != nil {
			return nil, siteErr(err)
		}
		if clubs == nil {
			clubs = []HistoryClub{}
		}
		return clubs, nil
	})
	p.Handle(protocol.MethodHistoryPast, func(ctx context.Context, params json.RawMessage) (any, error) {
		var q protocol.HistoryPastParams
		if err := json.Unmarshal(params, &q); err != nil {
			return nil, rpc.Errorf(rpc.CodeInvalidParams, "history.past: %v", err)
		}
		evs, more, err := h.Past(ctx, q.Source, q.ClubKey, q.Offset, q.Caller)
		if err != nil {
			return nil, siteErr(err)
		}
		if evs == nil {
			evs = []HistoryPastEvent{}
		}
		return protocol.HistoryPast{Events: evs, More: more}, nil
	})
	p.Handle(protocol.MethodHistoryResults, func(ctx context.Context, params json.RawMessage) (any, error) {
		var q protocol.HistoryResultsParams
		if err := json.Unmarshal(params, &q); err != nil {
			return nil, rpc.Errorf(rpc.CodeInvalidParams, "history.results: %v", err)
		}
		res, err := h.Results(ctx, q.Source, q.ClubKey, q.EventID, q.Caller)
		if err != nil {
			return nil, siteErr(err)
		}
		return res, nil
	})
}

// OnPronouncePush tells the plugin's site a pronunciation changed here or on
// another site (pronounce.push): pilotID is this laptop's pilot. Return
// applied, or now — what the site holds when it kept a newer one (the app
// adopts it). ErrPilotNotThere: the pilot isn't on the site; any other error
// keeps the change waiting (tried again on the next flush).
func (p *Plugin) OnPronouncePush(fn func(ctx context.Context, site, pilotID string, c PronounceChange) (applied bool, now *PronounceChange, err error)) {
	p.Handle(protocol.MethodPronouncePush, func(ctx context.Context, params json.RawMessage) (any, error) {
		var q protocol.PronouncePushParams
		if err := json.Unmarshal(params, &q); err != nil {
			return nil, rpc.Errorf(rpc.CodeInvalidParams, "pronounce.push: %v", err)
		}
		applied, now, err := fn(ctx, q.Site, q.PilotID, q.Change)
		if err != nil {
			return nil, siteErr(err)
		}
		return protocol.PronouncePushResult{Applied: applied, Now: now}, nil
	})
}

// PronounceFromSite brings in the site's pronunciation of one of this
// laptop's pilots (UpdatedAt is required: newest wins; on the same time the
// pilot's own edit beats an official's). It reports whether it was taken; a
// taken one goes to the pilot here and on to the other sites.
func (p *Plugin) PronounceFromSite(ctx context.Context, site, pilotID string, c PronounceChange) (bool, error) {
	var res protocol.PronounceFromSiteResult
	err := p.Call(ctx, protocol.MethodPronounceFromSite, protocol.PronounceFromSiteParams{Site: site, PilotID: pilotID, Change: c}, &res)
	return res.Applied, err
}

// PronounceFlush tells the sites the changes that waited for a pilot ("" =
// every pilot), e.g. once the plugin's site can be reached again.
func (p *Plugin) PronounceFlush(ctx context.Context, pilotID string) error {
	return p.Call(ctx, protocol.MethodPronounceFlush, protocol.PronounceFlushParams{PilotID: pilotID}, nil)
}
