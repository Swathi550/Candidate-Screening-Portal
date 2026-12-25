import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

// The model has no skeleton or face shapes, so the face is animated in shaders.
const canvas = document.getElementById("avatar");
const stage = canvas.parentElement;
const loading = document.getElementById("loading");
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const u = { time: { value: 0 }, mouth: { value: 0 }, blink: { value: 0 }, nod: { value: 0 }, turn: { value: 0 } };
let speaking = false, nextBlink = 2;
window.setAvatarSpeaking = v => speaking = Boolean(v);

try {
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(22, 1, 0.1, 20);
    const resize = () => {
        const { clientWidth: w, clientHeight: h } = stage;
        renderer.setSize(w, h, false);
        camera.aspect = w / h;
        camera.position.set(0, 0.55, 2.35);
        camera.lookAt(0, 0.55, 0);
        camera.updateProjectionMatrix();
    };
    new ResizeObserver(resize).observe(stage);

    new GLTFLoader().load("/static/models/female_avatar.glb", gltf => {
        gltf.scene.traverse(o => {
            if (!o.isMesh) return;
            const m = new THREE.MeshBasicMaterial({ map: o.material.map });
            m.onBeforeCompile = shader => {
                Object.assign(shader.uniforms, u);
                shader.vertexShader = "uniform float time,mouth,nod,turn; varying vec3 vP;\n" + shader.vertexShader.replace(
                    "#include <begin_vertex>", `#include <begin_vertex>
                    vP = position;
                    float head = smoothstep(.62,.70,position.y);
                    float jaw = smoothstep(.668,.690,position.y)*(1.-smoothstep(.722,.733,position.y))
                              * (1.-smoothstep(.025,.05,abs(position.x-.017))) * step(.02,position.z);
                    transformed.y -= jaw*mouth*.006;
                    transformed.x += turn*head*(position.z+.02);
                    transformed.z -= turn*head*position.x;
                    transformed.z += nod*head*(position.y-.65);
                    transformed.y -= nod*head*position.z;
                    transformed.z += sin(time*1.6)*.0025*smoothstep(.2,.45,position.y)*(1.-head);`);
                shader.fragmentShader = "uniform float mouth,blink; varying vec3 vP;\n" + shader.fragmentShader.replace(
                    "#include <map_fragment>", `#include <map_fragment>
                    if (vP.z > .02) {
                        vec2 lip = (vP.xy - vec2(.0167,.7297)) / vec2(.021, .0006 + mouth*.0048);
                        float open = (1.-smoothstep(.6,1.,length(lip))) * step(.08,mouth);
                        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.045,.008,.008), open);
                        for (int i = 0; i < 2; i++) {
                            vec2 e = vP.xy - vec2(i == 0 ? -.022 : .054, .8005);
                            float lid = 1.-smoothstep(.75,1.,length(e/vec2(.015,.0085)));
                            float closed = lid * step(.0085 - blink*.017, e.y);
                            diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.40,.21,.16), closed);
                            diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.04,.02,.02),
                                lid * smoothstep(.6,.9,blink) * (1.-smoothstep(.0006,.0018,abs(e.y+.001))));
                        }
                    }`);
            };
            o.material = m;
        });
        scene.add(gltf.scene);
        loading.hidden = true;
    }, undefined, () => loading.textContent = "The character could not be loaded. You can still continue.");

    const started = performance.now();
    renderer.setAnimationLoop(() => {
        const t = (performance.now() - started) / 1000;
        u.time.value = calm ? 0 : t;
        // Two mixed waves give an uneven, syllable-like lip movement.
        const target = speaking ? Math.abs(Math.sin(t * 11) * .7 + Math.sin(t * 6.3) * .3) : 0;
        u.mouth.value += (target - u.mouth.value) * .35;
        const since = t - nextBlink;
        u.blink.value = since > 0 && since < .18 ? Math.sin(since / .18 * Math.PI) : 0;
        if (since > .18) nextBlink = t + 2 + Math.random() * 3;
        u.turn.value = calm ? 0 : Math.sin(t * .5) * .035;
        u.nod.value = calm ? 0 : Math.sin(t * .8) * .008 + (speaking ? Math.sin(t * 3.1) * .025 : 0);
        renderer.render(scene, camera);
    });
} catch (e) {
    loading.textContent = "3D is not available in this browser. You can still continue.";
}
