import React, { useState, useEffect } from 'react';
import { Plus, Edit2, Trash2, Search, X, ArrowLeft, Users, Mail, UserCheck } from 'lucide-react';

const StudentManagement = () => {
    const [students, setStudents] = useState([]);
    const [faculty, setFaculty] = useState([]);
    const [searchQuery, setSearchQuery] = useState('');
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [currentStudent, setCurrentStudent] = useState(null);
    const [loading, setLoading] = useState(true);

    const API_BASE = '/api';

    useEffect(() => {
        loadStudents();
        loadFaculty();
    }, []);

    const loadStudents = async () => {
        try {
            const res = await fetch(`${API_BASE}/students`);
            const data = await res.json();
            setStudents(data);
        } catch (error) {
            console.error('Failed to load students:', error);
        } finally {
            setLoading(false);
        }
    };

    const loadFaculty = async () => {
        try {
            const res = await fetch(`${API_BASE}/faculty`);
            const data = await res.json();
            setFaculty(data);
        } catch (error) {
            console.error('Failed to load faculty:', error);
        }
    };

    const filteredStudents = students.filter(student => {
        if (!searchQuery) return true;
        const q = searchQuery.toLowerCase();
        return (
            student.name?.toLowerCase().includes(q) ||
            student.registration_number?.toLowerCase().includes(q) ||
            student.faculty_name?.toLowerCase().includes(q)
        );
    });

    const handleDelete = async (id) => {
        if (!confirm('Are you sure you want to delete this student?')) return;

        try {
            await fetch(`${API_BASE}/students/${id}`, { method: 'DELETE' });
            loadStudents();
        } catch (error) {
            alert('Failed to delete student');
        }
    };

    const handleSave = async (e) => {
        e.preventDefault();
        const formData = new FormData(e.target);
        const studentData = {
            registration_number: formData.get('registration_number'),
            name: formData.get('name'),
            faculty_advisor_id: formData.get('faculty_advisor_id') || null,
        };

        try {
            if (currentStudent) {
                await fetch(`${API_BASE}/students/${currentStudent.id}`, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(studentData)
                });
            } else {
                await fetch(`${API_BASE}/students`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(studentData)
                });
            }
            loadStudents();
            closeModal();
        } catch (error) {
            alert('Failed to save student');
        }
    };

    const openModal = (student = null) => {
        setCurrentStudent(student);
        setIsModalOpen(true);
    };

    const closeModal = () => {
        setCurrentStudent(null);
        setIsModalOpen(false);
    };

    return (
        <div className="space-y-6 pb-24">
            <div className="flex justify-between items-center">
                <div className="flex items-center gap-3">
                    <div className="p-3 bg-emerald-500/20 rounded-xl text-emerald-400">
                        <Users size={32} />
                    </div>
                    <div>
                        <h1 className="text-3xl font-bold mb-1">Student Management</h1>
                        <p className="text-gray-400">Manage student records and faculty advisors</p>
                    </div>
                </div>
                <button
                    onClick={() => openModal()}
                    className="bg-emerald-600 hover:bg-emerald-500 text-white px-6 py-3 rounded-xl font-bold flex items-center gap-2 transition-all shadow-lg active:scale-95"
                >
                    <Plus size={20} />
                    Add Student
                </button>
            </div>

            <div className="glass-panel p-6 border-white/5 bg-black/40">
                <div className="mb-6 relative">
                    <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-400" size={20} />
                    <input
                        type="text"
                        placeholder="Search by name, registration number, or faculty advisor..."
                        className="w-full bg-black/40 border border-white/10 rounded-xl py-3 pl-12 pr-12 text-white placeholder:text-gray-500 focus:outline-none focus:border-emerald-500/50 transition-all"
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                    />
                    {searchQuery && (
                        <button
                            onClick={() => setSearchQuery('')}
                            className="absolute right-4 top-1/2 -translate-y-1/2 p-1 hover:bg-white/10 rounded-full text-gray-400"
                        >
                            <X size={16} />
                        </button>
                    )}
                </div>

                {loading ? (
                    <div className="py-12 text-center text-gray-500">Loading...</div>
                ) : (
                    <table className="w-full text-left border-separate border-spacing-y-2">
                        <thead>
                            <tr className="text-gray-500 text-sm uppercase tracking-wider">
                                <th className="py-2 px-6 font-medium">Name</th>
                                <th className="py-2 px-6 font-medium">Registration #</th>
                                <th className="py-2 px-6 font-medium">Faculty Advisor</th>
                                <th className="py-2 px-6 font-medium text-right">Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            {filteredStudents.length > 0 ? (
                                filteredStudents.map((student) => (
                                    <tr key={student.id} className="group hover:bg-white/5 transition-all duration-300">
                                        <td className="py-4 px-6 font-semibold text-white bg-white/5 rounded-l-xl group-hover:bg-white/10">
                                            <div className="flex items-center gap-2">
                                                <div className="w-8 h-8 rounded-full bg-emerald-500/20 flex items-center justify-center text-emerald-400 font-bold text-sm">
                                                    {student.name.charAt(0)}
                                                </div>
                                                {student.name}
                                            </div>
                                        </td>
                                        <td className="py-4 px-6 text-gray-400 font-mono text-sm bg-white/5 group-hover:bg-white/10">
                                            {student.registration_number}
                                        </td>
                                        <td className="py-4 px-6 bg-white/5 group-hover:bg-white/10">
                                            {student.faculty_name ? (
                                                <div className="flex items-center gap-2">
                                                    <UserCheck size={16} className="text-emerald-400" />
                                                    <div>
                                                        <div className="text-sm font-medium">{student.faculty_name}</div>
                                                        <div className="text-xs text-gray-500 flex items-center gap-1">
                                                            <Mail size={12} /> {student.faculty_email}
                                                        </div>
                                                    </div>
                                                </div>
                                            ) : (
                                                <span className="text-gray-600 text-sm">Not assigned</span>
                                            )}
                                        </td>
                                        <td className="py-4 px-6 text-right bg-white/5 rounded-r-xl group-hover:bg-white/10">
                                            <div className="flex justify-end gap-4">
                                                <button
                                                    onClick={() => openModal(student)}
                                                    className="p-2 text-gray-400 hover:text-emerald-400 transition-colors"
                                                >
                                                    <Edit2 size={20} />
                                                </button>
                                                <button
                                                    onClick={() => handleDelete(student.id)}
                                                    className="p-2 text-gray-400 hover:text-red-400 transition-colors"
                                                >
                                                    <Trash2 size={20} />
                                                </button>
                                            </div>
                                        </td>
                                    </tr>
                                ))
                            ) : (
                                <tr>
                                    <td colSpan="4" className="py-12 text-center text-gray-500 bg-white/5 rounded-xl">
                                        No students found
                                    </td>
                                </tr>
                            )}
                        </tbody>
                    </table>
                )}
            </div>

            {/* Modal */}
            {isModalOpen && (
                <div className="fixed inset-0 bg-black/80 flex items-center justify-center p-4 z-50 backdrop-blur-sm animate-fade-in">
                    <div className="glass-panel w-full max-w-lg p-8 relative animate-scale-in">
                        <button
                            onClick={closeModal}
                            className="absolute top-4 right-4 text-gray-400 hover:text-white transition-colors"
                        >
                            <X size={24} />
                        </button>

                        <h2 className="text-2xl font-bold mb-6">
                            {currentStudent ? 'Edit Student' : 'Add New Student'}
                        </h2>

                        <form onSubmit={handleSave} className="space-y-4">
                            <div>
                                <label className="block text-sm font-medium text-gray-300 mb-2">Full Name</label>
                                <input
                                    name="name"
                                    defaultValue={currentStudent?.name}
                                    type="text"
                                    className="input-field mb-0"
                                    placeholder="John Doe"
                                    required
                                />
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-300 mb-2">Registration Number</label>
                                <input
                                    name="registration_number"
                                    defaultValue={currentStudent?.registration_number}
                                    type="text"
                                    className="input-field mb-0"
                                    placeholder="2025IT1001"
                                    required
                                />
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-300 mb-2">Faculty Advisor</label>
                                <select
                                    name="faculty_advisor_id"
                                    defaultValue={currentStudent?.faculty_advisor_id || ''}
                                    className="input-field mb-0"
                                >
                                    <option value="">Select Faculty Advisor</option>
                                    {faculty.map(f => (
                                        <option key={f.id} value={f.id}>
                                            {f.name} ({f.email})
                                        </option>
                                    ))}
                                </select>
                                <p className="text-xs text-gray-500 mt-1">
                                    Faculty advisor will receive email alerts for bunking incidents
                                </p>
                            </div>

                            <div className="pt-4 flex justify-end gap-3">
                                <button type="button" onClick={closeModal} className="btn btn-outline">
                                    Cancel
                                </button>
                                <button type="submit" className="btn btn-primary">
                                    Save Student
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            )}

            <style jsx>{`
                @keyframes fade-in {
                    from { opacity: 0; }
                    to { opacity: 1; }
                }
                @keyframes scale-in {
                    from { opacity: 0; transform: scale(0.95); }
                    to { opacity: 1; transform: scale(1); }
                }
                .animate-fade-in {
                    animation: fade-in 0.2s ease-out;
                }
                .animate-scale-in {
                    animation: scale-in 0.3s cubic-bezier(0.16, 1, 0.3, 1);
                }
            `}</style>
        </div>
    );
};

export default StudentManagement;
