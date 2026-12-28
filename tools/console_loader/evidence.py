"""Exclusive session journal. Only a sealed result counts as data."""
import fcntl
import hashlib
import json
import os
import secrets
from pathlib import Path
from .job import FAULT, Job, Result, completion


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, data):
    tmp = path.with_suffix('.pending')
    with tmp.open('wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)
    sync_directory(path.parent)


def sync_directory(path):
    fd = os.open(path, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Journal:
    def __init__(self, root, metadata):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = (self.root / '.lock').open('a')
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.restore(metadata)
        except BaseException:
            self.close()
            raise

    def restore(self, metadata):
        identity = self.root / 'session.json'
        if not identity.exists():
            save(identity, json.dumps(dict(session=secrets.randbelow(0xffffffff)+1,
                                           metadata=metadata)).encode())
        info = json.loads(identity.read_bytes())
        if info['metadata'] != metadata:
            raise ValueError('session provenance changed')
        self.metadata = metadata
        self.session = info['session']
        self.seq = max((int(p.name) for p in self.root.iterdir() if p.name.isdigit()), default=0)
        self.faults = 0
        counter = self.root / 'resets'
        resets = int(counter.read_text()) if counter.exists() else 0
        if not 0 <= resets <= 20:
            raise ValueError('invalid reset counter')
        previous = 0
        for seq in range(1, self.seq + 1):
            folder = self.root / str(seq)
            if not folder.is_dir():
                raise ValueError('missing job directory')
            if (folder / 'seal.json').exists():
                _, result = self.replay(seq)
                manifest = json.loads((folder / 'manifest.json').read_bytes())
                after = json.loads((folder / 'seal.json').read_bytes())['resets']
                if manifest['faults'] != self.faults or not previous <= manifest['resets'] <= after <= resets:
                    raise ValueError('inconsistent session counters')
                previous = after
                self.faults += int(result.kind == FAULT)
        self.interrupted = self.seq and not (self.root / str(self.seq) / 'seal.json').exists()

    def begin(self, payload, inputs, prediction, *, resets=0, **options):
        job = Job(self.session, self.seq + 1, payload, inputs, **options)
        folder = self.root / str(job.seq)
        folder.mkdir()
        self.seq = job.seq
        sync_directory(self.root)
        for name, data in [('payload', payload), ('inputs', inputs), ('prediction', prediction)]:
            save(folder / (name + '.bin'), data)
        manifest = self.manifest(job, prediction, resets)
        save(folder / 'manifest.json', json.dumps(manifest, sort_keys=True).encode())
        return folder, job

    def manifest(self, job, prediction, resets):
        payload, inputs = job.payload, job.inputs
        manifest = dict(via='loader', provenance=self.metadata, session=self.session,
                        seq=job.seq, faults=self.faults, resets=resets, nonce=job.nonce,
                        descriptor=job.descriptor().hex(),
                        payload_sha256=digest(payload), input_sha256=digest(inputs),
                        prediction_sha256=digest(prediction), job_class=job.job_class)
        return manifest

    def replay(self, seq):
        """Recheck stored bytes and session identity. Integrity only, no authentication."""
        folder = self.root / str(seq)
        seal = json.loads((folder / 'seal.json').read_bytes())
        encoded = (folder / 'manifest.json').read_bytes()
        manifest = json.loads(encoded)
        desc = bytes.fromhex(manifest['descriptor'])
        job = Job.decode(desc, (folder / 'payload.bin').read_bytes(),
                         (folder / 'inputs.bin').read_bytes())
        prediction = (folder / 'prediction.bin').read_bytes()
        expected = self.manifest(job, prediction, manifest['resets'])
        expected['faults'] = manifest['faults']
        if job.session != self.session or job.seq != seq or manifest != expected:
            raise ValueError('job provenance mismatch')
        raw = (folder / 'result.bin').read_bytes()
        status = (folder / 'status.bin').read_bytes()
        result = Result.decode(job, raw)
        if status != completion(desc, raw) or seal != dict(
                manifest_sha256=digest(encoded), status_sha256=digest(status),
                result_sha256=digest(raw), kind=result.kind, resets=seal['resets']):
            raise ValueError('job seal mismatch')
        return job, result

    def close(self):
        self.lock.close()
