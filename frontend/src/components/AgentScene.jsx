import { useEffect, useRef } from 'react';
import * as THREE from 'three';

export default function AgentScene({ paused = false }) {
  const host = useRef(null);
  const pausedRef = useRef(paused);
  useEffect(() => { pausedRef.current = paused; }, [paused]);
  useEffect(() => {
    const container = host.current;
    let renderer;
    try { renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: 'low-power' }); }
    catch { container.dataset.fallback = 'true'; return undefined; }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.7));
    container.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 100);
    camera.position.set(0, 0, 15);
    const group = new THREE.Group();
    scene.add(group);
    const mint = new THREE.Color('#a8e6c3');
    const curves = [];
    const lineMaterial = new THREE.LineBasicMaterial({ color: mint, transparent: true, opacity: .23 });
    for (let i = 0; i < 11; i++) {
      const y = (i - 5) * .49;
      const curve = new THREE.CubicBezierCurve3(new THREE.Vector3(-10, y, (i % 3) * .35), new THREE.Vector3(-4, y * 1.6, 0), new THREE.Vector3(-2, 0, 0), new THREE.Vector3(0, 0, 0));
      curves.push(curve);
      group.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(curve.getPoints(80)), lineMaterial));
    }
    const outputCurve = new THREE.CubicBezierCurve3(new THREE.Vector3(0, 0, 0), new THREE.Vector3(3, 0, 0), new THREE.Vector3(6, .2, 0), new THREE.Vector3(10, 2, 0));
    group.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(outputCurve.getPoints(100)), new THREE.LineBasicMaterial({ color: mint, transparent: true, opacity: .8 })));
    curves.push(outputCurve);
    const core = new THREE.Mesh(new THREE.IcosahedronGeometry(.55, 2), new THREE.MeshBasicMaterial({ color: '#a8e6c3', wireframe: true, transparent: true, opacity: .6 }));
    group.add(core);
    const orb = new THREE.Mesh(new THREE.SphereGeometry(.35, 24, 16), new THREE.MeshBasicMaterial({ color: '#92d9b0' }));
    group.add(orb);
    const particleGeometry = new THREE.SphereGeometry(.038, 8, 8);
    const particleMaterial = new THREE.MeshBasicMaterial({ color: '#c5f9d8' });
    const particles = curves.map(() => { const p = new THREE.Mesh(particleGeometry, particleMaterial); group.add(p); return p; });
    const media = window.matchMedia('(prefers-reduced-motion: reduce)');
    let visible = true;
    let pointer = 0;
    let clock = 0;
    let frame;
    const move = e => { pointer = (e.clientX / window.innerWidth - .5) * .1; };
    const resize = () => { const { width, height } = container.getBoundingClientRect(); renderer.setSize(width, height); camera.aspect = width / Math.max(height, 1); camera.updateProjectionMatrix(); };
    const observer = new ResizeObserver(resize);
    observer.observe(container);
    const intersection = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; });
    intersection.observe(container);
    const render = () => {
      frame = requestAnimationFrame(render);
      if (!visible || document.hidden) return;
      if (!pausedRef.current && !media.matches) clock += .003;
      group.rotation.y += (pointer - group.rotation.y) * .035;
      core.rotation.z = clock * .25;
      core.rotation.y = clock * .4;
      particles.forEach((particle, i) => particle.position.copy(curves[i].getPoint((clock * (i === 11 ? .32 : .12) + i / 12) % 1)));
      renderer.render(scene, camera);
    };
    window.addEventListener('pointermove', move, { passive: true });
    resize(); render();
    return () => {
      cancelAnimationFrame(frame); observer.disconnect(); intersection.disconnect();
      window.removeEventListener('pointermove', move);
      scene.traverse(object => { object.geometry?.dispose(); if (object.material) object.material.dispose(); });
      renderer.dispose(); renderer.domElement.remove();
    };
  }, []);
  return <div className="agent-scene" ref={host} aria-hidden="true"><div className="scene-fallback" /></div>;
}
