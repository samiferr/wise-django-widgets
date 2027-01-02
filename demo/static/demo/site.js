(() => {
    if (matchMedia('(pointer: coarse)').matches) return;

    function initOverlayScrollbar() {
        const root = document.documentElement;
        const track = document.createElement('div');
        const thumb = document.createElement('div');

        track.className = 'ws-demo-scrollbar';
        thumb.className = 'ws-demo-scrollbar__thumb';
        track.setAttribute('aria-hidden', 'true');
        track.append(thumb);
        document.body.append(track);
        root.classList.add('ws-demo-overlay-scrollbar');

        let frame = 0;
        let drag = null;

        const metrics = () => {
            const scrollHeight = root.scrollHeight;
            const clientHeight = root.clientHeight;
            const maxScroll = Math.max(0, scrollHeight - clientHeight);
            const thumbHeight = Math.max(
                Math.min(32, clientHeight),
                clientHeight * clientHeight / scrollHeight,
            );

            return {
                maxScroll,
                maxTop: Math.max(0, clientHeight - thumbHeight),
                thumbHeight,
            };
        };

        const update = () => {
            frame = 0;
            const { maxScroll, maxTop, thumbHeight } = metrics();
            track.classList.toggle('ws-demo-scrollbar--visible', maxScroll > 0);
            if (!maxScroll) return;

            const top = maxTop ? window.scrollY / maxScroll * maxTop : 0;
            thumb.style.height = `${thumbHeight}px`;
            thumb.style.transform = `translateY(${top}px)`;
        };

        const schedule = () => {
            if (!frame) frame = requestAnimationFrame(update);
        };

        thumb.addEventListener('pointerdown', event => {
            if (event.button || drag) return;

            const { maxScroll, maxTop } = metrics();
            if (maxScroll <= 0 || maxTop <= 0) return;

            event.preventDefault();
            drag = {
                pointerId: event.pointerId,
                startY: event.clientY,
                startScroll: window.scrollY,
                maxScroll,
                maxTop,
            };
            thumb.setPointerCapture(event.pointerId);
            track.classList.add('ws-demo-scrollbar--dragging');
        });

        thumb.addEventListener('pointermove', event => {
            if (!drag || event.pointerId !== drag.pointerId) return;

            const delta = (event.clientY - drag.startY) / drag.maxTop * drag.maxScroll;
            window.scrollTo(0, Math.max(0, Math.min(drag.maxScroll, drag.startScroll + delta)));
        });

        const endDrag = event => {
            if (!drag || event.pointerId !== drag.pointerId) return;

            drag = null;
            track.classList.remove('ws-demo-scrollbar--dragging');
            if (thumb.hasPointerCapture(event.pointerId)) thumb.releasePointerCapture(event.pointerId);
        };

        thumb.addEventListener('pointerup', endDrag);
        thumb.addEventListener('pointercancel', endDrag);
        thumb.addEventListener('lostpointercapture', () => {
            drag = null;
            track.classList.remove('ws-demo-scrollbar--dragging');
        });

        track.addEventListener('pointerdown', event => {
            if (event.target !== track) return;

            const { maxScroll, maxTop, thumbHeight } = metrics();
            if (maxScroll <= 0 || maxTop <= 0) return;

            event.preventDefault();
            const top = Math.max(0, Math.min(maxTop, event.clientY - thumbHeight / 2));
            window.scrollTo(0, top / maxTop * maxScroll);
        });

        window.addEventListener('scroll', schedule, { passive: true });
        window.addEventListener('resize', schedule);
        window.addEventListener('load', schedule);
        document.addEventListener('ws-tabs:loaded', schedule);
        document.fonts?.ready.then(schedule);

        if ('ResizeObserver' in window) {
            new ResizeObserver(schedule).observe(document.body);
        }
        new MutationObserver(mutations => {
            if (mutations.some(mutation => !track.contains(mutation.target))) schedule();
        }).observe(document.body, {
            attributes: true,
            childList: true,
            characterData: true,
            subtree: true,
        });

        schedule();
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initOverlayScrollbar);
    else initOverlayScrollbar();
})();
