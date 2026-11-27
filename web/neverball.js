// What Neverball's C code calls on its web page (EM_ASM: Neverball.quit, Neverball.refreshReplays), for a page that
// starts the game with callMain, and two things Neverball's own page (js/index.html) does that the game relies on.

var Neverball = {
	// The game ended (Exit, on the title screen): as when a program exits
	quit() {
		Module.onExit?.(0);
	},
	// A replay was saved: Neverball's page lists the replays to download, which isn't done here
	refreshReplays() {},
};

// While a level is played, the pointer is locked to the game, and the browser releases it on Escape, which it keeps
// from the game: then the game pauses, as Escape does on the desktop (the main loop pauses on this event only while
// the pointer is grabbed). And Firefox reports a bogus jump as the first movement after the pointer is locked:
// that's dropped, as Neverball's page does.
(() => {
	const PAUSE = 0;   // USER_EVENT_PAUSE in ball/main.c
	const firefox = navigator.userAgent.toLowerCase().includes("firefox");
	let dropNextMove = false;
	document.addEventListener("pointerlockchange", () => {
		if (!document.pointerLockElement) {
			if (Module.calledRun) Module._push_user_event(PAUSE);
		} else if (firefox) {
			dropNextMove = true;
		}
	});
	window.addEventListener("mousemove", (event) => {
		if (dropNextMove) {
			dropNextMove = false;
			event.stopImmediatePropagation();
		}
	}, true);
})();
